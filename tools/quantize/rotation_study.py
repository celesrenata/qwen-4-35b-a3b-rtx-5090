"""Rotation as an independent optimisation axis for Qwen4's partial-RoPE attention (IGNITION section 6). CPU only.

Physical layout, read from the pinned engine (src/models/qwen4exp/kernels/native_rope.cu:49-66):
  head_dim 256; the first n_rot = 64 channels are rotary; rotary pair p (0..31) is (channel p, channel p + 32);
  channels 64..255 pass through RoPE unchanged. IMRoPE only chooses the position (t, h or w) per pair; for text all equal.
Engine KV path with `--kv nvfp4` (decode/layer.cpp:1176-1240): K = norm -> RoPE -> H256 -> quantize; V = H256 -> quantize;
Q = norm -> RoPE -> H256; output = H256(attn). So the engine rotates AFTER RoPE, on all 256 channels, K and V and Q.

Mathematics used here:
  * scores: for any orthogonal T, (T q).(T k) = q.k, so a transform applied after RoPE to both q and k is exact.
  * before RoPE it is exact only if T commutes with R(pos) for every position. T commutes iff it acts inside the
    non-rotary subspace (where R is the identity) or is itself a function of the rotary pairs' rotations; a Hadamard over
    the rotary channels does not commute.
  * values: output = sum_i p_i v_i, so rotating V by T_v and the output by T_v^T is exact for any orthogonal T_v.
Variants are named <kind>@<subspace>: kind in r0, r16 (16-point WHT per 16-channel block), r128 (128-point WHT per
128-channel half), r256; subspace in all, rotary (channels 0..63), nonrotary (64..255). A variant exists only where the
transform's block fits wholly inside the subspace; the others are reported as not justified.
"""
from __future__ import annotations

import numpy as np

HEAD_DIM, N_ROT = 256, 64
ROT_IDX = np.arange(0, N_ROT)
NONROT_IDX = np.arange(N_ROT, HEAD_DIM)


def hadamard(n: int) -> np.ndarray:
    h = np.array([[1.0]])
    while h.shape[0] < n:
        h = np.block([[h, h], [h, -h]])
    return h / np.sqrt(n)


def variant_matrix(kind: str, subspace: str = "all") -> np.ndarray | None:
    """256x256 orthogonal matrix of the variant, or None when it is not mathematically justified in that subspace."""
    if kind == "r0":
        return np.eye(HEAD_DIM)
    block = {"r16": 16, "r128": 128, "r256": 256}[kind]
    allowed = {"all": np.arange(HEAD_DIM), "rotary": ROT_IDX, "nonrotary": NONROT_IDX}[subspace]
    t = np.eye(HEAD_DIM)
    h = hadamard(block)
    starts = range(0, HEAD_DIM, block)
    used = False
    for s in starts:
        idx = np.arange(s, s + block)
        if subspace == "all" or np.isin(idx, allowed).all():
            t[np.ix_(idx, idx)] = h
            used = True
    return t if used else None


def mixes_rotary_and_nonrotary(t: np.ndarray) -> bool:
    off = t[np.ix_(ROT_IDX, NONROT_IDX)]
    return bool(np.abs(off).max() > 1e-12)


def partial_rope(x: np.ndarray, pos: np.ndarray, theta: float = 1e7) -> np.ndarray:
    """Engine layout: pairs (p, p+32) of the first 64 channels rotate by pos * theta^(-2p/64); the rest pass through."""
    x = np.asarray(x, np.float64).copy()
    p = np.arange(N_ROT // 2)
    ang = pos[:, None] * theta ** (-2.0 * p / N_ROT)
    c, s = np.cos(ang), np.sin(ang)
    a, b = x[:, p].copy(), x[:, p + N_ROT // 2].copy()
    x[:, p] = a * c - b * s
    x[:, p + N_ROT // 2] = a * s + b * c
    return x


def attention(q, k, v, scale=None):
    scale = scale or 1.0 / np.sqrt(q.shape[-1])
    s = (q @ k.T) * scale
    s -= s.max(axis=1, keepdims=True)
    p = np.exp(s)
    p /= p.sum(axis=1, keepdims=True)
    return p @ v, p


def equivalence_error(kind: str, subspace: str, *, order: str = "after_rope", n_q: int = 8, n_kv: int = 64, seed: int = 0) -> dict:
    """Max |output difference| between plain attention and attention through the variant, unquantised, float64.
    order 'after_rope': T applied to q, k after RoPE (what the engine does). 'before_rope': T applied before RoPE."""
    t = variant_matrix(kind, subspace)
    if t is None:
        return {"justified": False}
    rng = np.random.default_rng(seed)
    q, k, v = (rng.standard_normal((n, HEAD_DIM)) for n in (n_q, n_kv, n_kv))
    qpos, kpos = np.arange(n_kv - n_q, n_kv, dtype=np.float64), np.arange(n_kv, dtype=np.float64)
    o_ref, _ = attention(partial_rope(q, qpos), partial_rope(k, kpos), v)
    if order == "after_rope":
        qq, kk = partial_rope(q, qpos) @ t.T, partial_rope(k, kpos) @ t.T
    else:
        qq, kk = partial_rope(q @ t.T, qpos), partial_rope(k @ t.T, kpos)
    o, _ = attention(qq, kk, v @ t.T)          # V rotated by the same family
    o = o @ t                                  # output rotated back (T orthogonal: inverse is T^T; row-vector form @ T)
    return {"justified": True, "max_abs_diff": float(np.abs(o - o_ref).max()), "mixes_rotary_and_nonrotary": mixes_rotary_and_nonrotary(t),
            "commutes_with_rope": bool(commutes_with_rope(t))}


def commutes_with_rope(t: np.ndarray, positions=(1.0, 7.0, 1234.0, 1_000_000.0)) -> bool:
    """T R(pos) == R(pos) T for the 256x256 matrix form of RoPE at several positions."""
    for m in positions:
        r = partial_rope(np.eye(HEAD_DIM), np.full(HEAD_DIM, m)).T      # column j = R e_j
        if not np.allclose(t @ r, r @ t, atol=1e-12):
            return False
    return True


# ---------------------------------------------------------------------------------------------- quantisation error (synthetic)
def synthetic_qkv(n_kv: int = 4096, n_q: int = 64, seed: int = 0):
    """Synthetic K/V/Q with Qwen-like structure: per-channel scale spread, a few outlier channels, rotary channels carrying
    position-dependent rotation. LABELLED SYNTHETIC [S]: no claim about the real model."""
    rng = np.random.default_rng(seed)
    ch = rng.lognormal(0.0, 0.8, HEAD_DIM)
    ch[rng.choice(HEAD_DIM, 6, replace=False)] *= 12.0
    k0 = rng.standard_normal((n_kv, HEAD_DIM)) * ch
    q0 = rng.standard_normal((n_q, HEAD_DIM)) * ch
    v = rng.standard_normal((n_kv, HEAD_DIM)) * rng.lognormal(0, 0.5, HEAD_DIM)
    kpos = np.arange(n_kv, dtype=np.float64)
    return partial_rope(q0, np.arange(n_kv - n_q, n_kv, dtype=np.float64)), partial_rope(k0, kpos), v


def quantised_attention_error(kind: str, subspace: str, rule: str = "legacy", **kw) -> dict | None:
    import foxfire_env  # noqa: F401
    from foxfire_quantize import kv_profiles as kvp
    t = variant_matrix(kind, subspace)
    if t is None:
        return None
    q, k, v = synthetic_qkv(**kw)
    o_ref, p_ref = attention(q, k, v)
    qr, kr, vr = q @ t.T, k @ t.T, v @ t.T
    kq = kvp.quantize_nvfp4_blocks(kr.astype(np.float32).reshape(-1, 16), rule)[2].reshape(kr.shape)
    vq = kvp.quantize_nvfp4_blocks(vr.astype(np.float32).reshape(-1, 16), rule)[2].reshape(vr.shape)
    o, p = attention(qr, kq.astype(np.float64), vq.astype(np.float64))
    o = o @ t
    rel = float(np.linalg.norm(o - o_ref) / np.linalg.norm(o_ref))
    kl = float(np.mean(np.sum(p_ref * (np.log(p_ref + 1e-300) - np.log(p + 1e-300)), axis=1)))
    return {"rel_l2_output": rel, "attn_kl": kl, "top1_agreement": float(np.mean(p_ref.argmax(1) == p.argmax(1))),
            "k_rel_l2": float(np.linalg.norm(kq - kr) / np.linalg.norm(kr)), "v_rel_l2": float(np.linalg.norm(vq - vr) / np.linalg.norm(vr))}


VARIANTS = [("r0", "all"), ("r16", "all"), ("r16", "rotary"), ("r16", "nonrotary"), ("r128", "all"), ("r128", "rotary"),
            ("r128", "nonrotary"), ("r256", "all"), ("r256", "rotary"), ("r256", "nonrotary")]


def study(seed: int = 0) -> list[dict]:
    rows = []
    for kind, sub in VARIANTS:
        e = equivalence_error(kind, sub)
        row = {"variant": f"{kind}@{sub}", **e}
        if e["justified"]:
            for rule in ("legacy", "f6"):
                row[rule] = quantised_attention_error(kind, sub, rule, seed=seed)
            row["before_rope_diff"] = equivalence_error(kind, sub, order="before_rope")["max_abs_diff"]
        rows.append(row)
    return rows


if __name__ == "__main__":
    import json
    print(json.dumps(study(), indent=1))
