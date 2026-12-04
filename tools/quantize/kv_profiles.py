"""Independent KV-cache precision profiles for the Qwen4 full-attention layers (IGNITION strategy amendment).

KV-0  BF16 numerical oracle.
KV-1  FP8 (E4M3, no scale) numerical reference and fallback.
KV-2  Qwen4-native NVFP4. Wire layout is NOT yet derived from the pinned engine; state `designed`.
KV-3  RATFIRE NVFP4 "f6" adapted to Qwen4: same E2M1 codes and E4M3 scale per 16 values as the legacy NVFP4 writer,
      but each block's scale is the better (lower block SSE) of the amax/6 and amax/4 candidates ("Four Over Six").
      The stored bytes are in the legacy format, so every legacy reader decodes them unchanged. Only the WRITER differs.
KV-4  Per-layer hybrid of KV-2 and KV-3. Not production-eligible without a measured per-layer justification.

What is reused from RATFIRE (inkling-2-mini-rtx-5090 @ d69eaae, read-only): the f6 candidate rule, the c0 tie-break,
the scale-code range [1, 126], the 2**-9 scale floor, E2M1 saturation at +-6 and the optional orthonormal key rotation
(patch 0011, tools/nvfp4-accuracy/nvfp4_eval.py). What is NOT ported: Inkling's head_dim 128 (80 B row = 64 B codes +
8 B scales + 8 B pad) and its r128 rotation. Qwen4 full-attention layers have head_dim 256, 2 KV heads, partial RoPE
(0.25) and only 10 of 40 layers hold attention KV. A 256-channel row is 128 B codes + 16 B scales = 144 B, no padding.
Inkling's argument that rotation helps because keys carry no RoPE does not carry over: Qwen4 keys do. Rotation is
therefore a separate axis (r0 / r16 / r128x2 / r256) to be measured, never assumed.

Implementation state of every item here is `implemented` (reference NumPy code) and CPU-qualified only where a test
says so. Nothing in this module is GPU-qualified, real-weight-qualified or production-qualified.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping

import numpy as np

import foxfire_env  # noqa: F401  (registers foxfire_quantize)
from foxfire_quantize import nvfp4_ref as nf

HEAD_DIM = 256
KV_HEADS = 2
FULL_ATTENTION_LAYERS = 10
BLOCK = 16
SCALE_FLOOR = 2.0 ** -9
SCALE_CODE_MIN, SCALE_CODE_MAX = 1, 126
ROTATIONS = ("r0", "r16", "r128", "r256")

# ----------------------------------------------------------------------------------------------- profiles
STATES = ("designed", "stub", "implemented", "CPU-qualified", "GPU-qualified", "real-weight-qualified",
          "production-qualified")


@dataclass(frozen=True)
class KVProfile:
    id: str
    name: str
    k_format: str                    # bf16 | fp8_e4m3 | nvfp4
    v_format: str
    scale_rule: str | None           # None | "legacy" | "f6"
    rotation: str                    # one of ROTATIONS; applies to K (and Q) only, V is never rotated
    role: str                        # oracle | fallback | candidate | preferred-candidate | conditional
    state: str
    bytes_per_head_row: int
    notes: str = ""
    per_layer: Mapping[int, str] | None = None   # KV-4 only: layer -> profile id of KV-2 or KV-3

    def bytes_per_cell(self, heads: int = KV_HEADS) -> int:
        """Bytes per token position per attention layer, K plus V."""
        return 2 * heads * self.bytes_per_head_row


_ROW = {"bf16": 2 * HEAD_DIM, "fp8_e4m3": HEAD_DIM, "nvfp4": HEAD_DIM // 2 + HEAD_DIM // BLOCK}   # 512, 256, 144

PROFILES: dict[str, KVProfile] = {
    "KV-0": KVProfile("KV-0", "BF16 numerical oracle", "bf16", "bf16", None, "r0", "oracle", "implemented", _ROW["bf16"],
                      "Exact reference; never a production memory target."),
    "KV-1": KVProfile("KV-1", "FP8 E4M3 numerical reference", "fp8_e4m3", "fp8_e4m3", None, "r0", "fallback",
                      "implemented", _ROW["fp8_e4m3"],
                      "Fallback and control. No per-block scale, matching docs/VRAM_BUDGET.md; a scaled FP8 variant "
                      "would be a separate profile."),
    "KV-2": KVProfile("KV-2", "Qwen4-native NVFP4", "nvfp4", "nvfp4", "legacy", "r256", "candidate", "designed",
                      _ROW["nvfp4"],
                      "Derived from the pinned engine (kernels/kv_q4.cu, kv_fp4.cuh): amax/6 E4M3 scale per 16, E2M1 codes, "
                      "no tensor scale, two groups per 18 B slot (144 B per head and array, no padding). The engine "
                      "applies a 256-point Hadamard to K, V and Q after RoPE (kv_rot); `--kv nvfp4` has no r0 option. "
                      "Layout is therefore derived; engine allocation is in kv_alloc.py. State stays `designed` until a GPU run."),
    "KV-3": KVProfile("KV-3", "RATFIRE NVFP4 f6 adapted to Qwen4", "nvfp4", "nvfp4", "f6", "r0", "preferred-candidate",
                      "implemented", _ROW["nvfp4"],
                      "Preferred production candidate IF it beats KV-2 without material quality regression; every such "
                      "claim is pending measurement. Rotation is a separate axis (see ROTATIONS)."),
    "KV-4": KVProfile("KV-4", "Per-layer hybrid KV-2/KV-3", "nvfp4", "nvfp4", None, "r0", "conditional", "designed",
                      _ROW["nvfp4"], "Only if per-layer measurements justify it (see validate_hybrid)."),
}

# Invariants that stay fixed while the KV profile varies (production validation enforces them).
INDEXER_CACHE_FORMAT = "fp32_pooled"   # engine-native at pin 53aa09a6: FP32 keys, one 128-value row per 4 cells (kv_alloc.py). No FP8 option exists.
GDN_STATE_FORMAT = "fp32"


class KVPolicyError(ValueError):
    pass


def validate_kv_policy(profile: str, *, indexer_cache: str = INDEXER_CACHE_FORMAT, gdn_state: str = GDN_STATE_FORMAT,
                       production: bool = True) -> None:
    if profile not in PROFILES:
        raise KVPolicyError(f"unknown KV profile {profile!r}")
    p = PROFILES[profile]
    if production and p.role == "oracle":
        raise KVPolicyError("KV-0 is a numerical oracle, not a production memory target")
    if production and indexer_cache != INDEXER_CACHE_FORMAT:
        raise KVPolicyError(f"the sparse indexer cache stays {INDEXER_CACHE_FORMAT} initially, got {indexer_cache!r}")
    if production and gdn_state != GDN_STATE_FORMAT:
        raise KVPolicyError(f"GDN recurrent state stays {GDN_STATE_FORMAT} initially, got {gdn_state!r}")


def validate_hybrid(per_layer: Mapping[int, str], evidence: Mapping[int, Mapping[str, float]] | None) -> None:
    """KV-4 needs every one of the 10 attention-layer slots assigned to KV-2 or KV-3, a measured per-layer comparison
    for each layer where KV-3 is chosen, and at least one layer of each kind (otherwise it is just KV-2 or KV-3)."""
    if len(per_layer) != FULL_ATTENTION_LAYERS:
        raise KVPolicyError(f"KV-4 must assign all {FULL_ATTENTION_LAYERS} attention layers, got {len(per_layer)}")
    bad = {v for v in per_layer.values() if v not in ("KV-2", "KV-3")}
    if bad:
        raise KVPolicyError(f"KV-4 layers may only use KV-2 or KV-3, got {sorted(bad)}")
    if len(set(per_layer.values())) < 2:
        raise KVPolicyError("a single-profile assignment is not a hybrid; use KV-2 or KV-3")
    for layer, pid in per_layer.items():
        ev = (evidence or {}).get(layer)
        if pid == "KV-3" and not (ev and ev.get("rel_l2_f6") is not None and ev.get("rel_l2_native") is not None
                                  and ev["rel_l2_f6"] < ev["rel_l2_native"]):
            raise KVPolicyError(f"layer {layer}: KV-3 chosen without measured evidence that it beats KV-2")


def hybrid_bytes_per_cell(per_layer: Mapping[int, str]) -> int:
    """KV-2 and KV-3 share the wire format, so a hybrid costs exactly what either costs (no memory argument for KV-4)."""
    return sum(PROFILES[v].bytes_per_cell() for v in per_layer.values())


# ----------------------------------------------------------------------------------------------- rotations
def _wht(x: np.ndarray, n: int) -> np.ndarray:
    """Normalised Walsh-Hadamard transform along the last axis (size n, power of two). Orthonormal involution."""
    lead = x.shape[:-1]
    y = x.astype(np.float32).reshape(lead + (-1, n))
    d = 1
    while d < n:
        z = y.reshape(lead + (-1, 2, d))
        lo, hi = z[..., 0, :].copy(), z[..., 1, :].copy()
        z[..., 0, :], z[..., 1, :] = lo + hi, lo - hi
        y = z.reshape(lead + (-1, n))
        d *= 2
    return (y / np.float32(np.sqrt(n))).reshape(x.shape).astype(np.float32)


def rotate(x: np.ndarray, kind: str) -> np.ndarray:
    """Rotate [..., 256] rows. r16: within each scale block; r128: each 128-channel half; r256: the whole row."""
    if x.shape[-1] != HEAD_DIM:
        raise ValueError(f"expected last dim {HEAD_DIM}")
    if kind == "r0":
        return np.asarray(x, np.float32)
    n = {"r16": 16, "r128": 128, "r256": 256}.get(kind)
    if n is None:
        raise ValueError(f"unknown rotation {kind!r}")
    return _wht(np.asarray(x, np.float32), n)


# ----------------------------------------------------------------------------------------------- writers
def _legacy_scale_code(amax: np.ndarray) -> np.ndarray:
    return np.clip(nf.e4m3_encode(np.maximum(amax, 6 * SCALE_FLOOR) / np.float32(6)), SCALE_CODE_MIN, SCALE_CODE_MAX)


def _c4_scale_code(amax: np.ndarray) -> np.ndarray:
    return np.clip(nf.e4m3_encode(np.maximum(amax, 4 * SCALE_FLOOR) / np.float32(4)), SCALE_CODE_MIN, SCALE_CODE_MAX)


def _encode_blocks(xb: np.ndarray, sc_code: np.ndarray):
    s = nf.E4M3[sc_code].astype(np.float32)
    t = np.clip(xb / s[:, None], -6.0, 6.0).astype(np.float32)
    mag = nf.e2m1_encode_magnitude(np.abs(t))
    code = (np.signbit(t).astype(np.uint8) << 3) | mag   # sign bit as the GPU writes it: -0.0 and underflowed negatives keep it
    dq = (nf.E2M1[code].astype(np.float32) * s[:, None]).astype(np.float32)
    return code, dq


SSE_MODES = ("f64", "f32fma", "f32sep")


def block_sse(xb: np.ndarray, dq: np.ndarray, mode: str = "f64") -> np.ndarray:
    """Per-block squared error of [N,16] blocks.
    f64     exact mathematical contract: float64 sum of squares of the float32 differences.
    f32fma  the GPU contract (RATFIRE patch 0011 kv4_scale_search): e = fl32(v - dq); each quad (4 consecutive channels)
            p = fma(e, e, p) in channel order, then (p0 + p1) + (p2 + p3). The fma is emulated in float64 (the product of
            two float32 values is exact there) and rounded once to float32; that rounds twice in rare cases, quantified
            by `fma_double_rounding_rate`. This is also what RATFIRE's NumPy reference does.
    f32sep  the same order with a separate multiply and add (what a compiler without contraction emits)."""
    if mode == "f64":
        return ((xb.astype(np.float64) - dq) ** 2).sum(axis=1)
    if mode not in SSE_MODES:
        raise ValueError(f"unknown SSE mode {mode!r}")
    d = (xb.astype(np.float32) - dq.astype(np.float32)).astype(np.float32).reshape(-1, 4, 4)
    p = np.zeros((d.shape[0], 4), np.float32)
    for i in range(4):
        e = d[:, :, i]
        if mode == "f32fma":
            p = (e.astype(np.float64) * e.astype(np.float64) + p.astype(np.float64)).astype(np.float32)
        else:
            p = (p + (e * e).astype(np.float32)).astype(np.float32)
    return ((p[:, 0] + p[:, 1]) + (p[:, 2] + p[:, 3])).astype(np.float32)


def quantize_nvfp4_blocks(xb: np.ndarray, rule: str, sse_mode: str = "f64"):
    """[N,16] float32 -> (codes [N,16] uint8, scale codes [N] uint8, dequantized [N,16]). rule: 'legacy' | 'f6'.
    f6 evaluates the amax/6 candidate first and replaces it only on a STRICTLY smaller block SSE (ties keep legacy).
    `sse_mode` selects the error arithmetic (see block_sse); 'f32fma' reproduces the GPU writer's decisions."""
    xb = np.asarray(xb, np.float32)
    if not np.isfinite(xb).all():
        raise nf.NonFiniteInputError("non-finite KV values")
    amax = np.abs(xb).max(axis=1)
    c0 = _legacy_scale_code(amax)
    codes, dq = _encode_blocks(xb, c0)
    if rule == "legacy":
        return codes, c0.astype(np.uint8), dq
    if rule != "f6":
        raise ValueError(f"unknown scale rule {rule!r}")
    sse0 = block_sse(xb, dq, sse_mode)
    c4 = _c4_scale_code(amax)
    codes4, dq4 = _encode_blocks(xb, c4)
    sse4 = block_sse(xb, dq4, sse_mode)
    take = (c4 != c0) & (sse4 < sse0)
    return (np.where(take[:, None], codes4, codes), np.where(take, c4, c0).astype(np.uint8),
            np.where(take[:, None], dq4, dq).astype(np.float32))


# ----------------------------------------------------------------------------------------------- writer policies (IGNITION 5)
# These select the SCALE RULE per tensor kind; the stored bytes and the reader are identical for all of them
# (the pinned engine's kv_fp4.cuh is byte-identical to RATFIRE's, see docs/F6_NUMERICAL_CHARACTERIZATION.md).
# F5 is an implementation of a selected policy (a fused SM120 kernel), not a policy: it must reproduce the F0..F4 bytes.
WRITER_POLICIES: dict[str, tuple[str, str]] = {
    "F0": ("legacy", "legacy"),   # native K, native V
    "F1": ("f6", "legacy"),       # f6 K, native V
    "F2": ("legacy", "f6"),       # native K, f6 V
    "F3": ("f6", "f6"),           # f6 K, f6 V
}


def writer_rules(policy: str, layer: int | None = None, per_layer: Mapping[int, tuple[str, str]] | None = None) -> tuple[str, str]:
    """(K rule, V rule) of a writer policy. F4 needs `per_layer` (layer -> (K rule, V rule)) covering every attention layer."""
    if policy in WRITER_POLICIES:
        return WRITER_POLICIES[policy]
    if policy == "F4":
        if per_layer is None or layer is None:
            raise KVPolicyError("F4 needs a per-layer K/V assignment and a layer index")
        if len(per_layer) != FULL_ATTENTION_LAYERS:
            raise KVPolicyError(f"F4 must assign all {FULL_ATTENTION_LAYERS} attention layers, got {len(per_layer)}")
        k, v = per_layer[layer]
        if {k, v} - {"legacy", "f6"}:
            raise KVPolicyError(f"layer {layer}: rules must be 'legacy' or 'f6', got {(k, v)}")
        return k, v
    raise KVPolicyError(f"unknown writer policy {policy!r}")


def quantize_kv_rows(k: np.ndarray, v: np.ndarray, policy: str, *, layer: int | None = None, per_layer=None,
                     rotation: str = "r0", sse_mode: str = "f64"):
    """Quantize K and V rows [N,256] under a writer policy. Returns (k_dq, v_dq) in the stored (rotated) domain.
    `rotation` is applied to both K and V, as the pinned engine's nvfp4 mode does (kv_rot)."""
    kr, vr = writer_rules(policy, layer, per_layer)
    out = []
    for x, rule in ((k, kr), (v, vr)):
        xr = rotate(np.asarray(x, np.float32), rotation)
        _, _, dq = quantize_nvfp4_blocks(xr.reshape(-1, BLOCK), rule, sse_mode)
        out.append(dq.reshape(xr.shape))
    return out[0], out[1]


def pack_row_bytes(codes: np.ndarray, scale_codes: np.ndarray) -> np.ndarray:
    """Stored bytes of [N,256] rows: 128 code bytes (channel 2i in byte i's LOW nibble) then 16 scale bytes."""
    n = codes.shape[0] // (HEAD_DIM // BLOCK)
    c = codes.reshape(n, HEAD_DIM)
    packed = (c[:, 0::2] | (c[:, 1::2] << 4)).astype(np.uint8)
    return np.concatenate([packed, scale_codes.reshape(n, HEAD_DIM // BLOCK).astype(np.uint8)], axis=1)


def unpack_row_bytes(rows: np.ndarray) -> np.ndarray:
    """Inverse of pack_row_bytes + decode: the single reader shared by KV-2 and KV-3 -> float32 [N,256]."""
    rows = np.asarray(rows, np.uint8)
    codes = nf.unpack_codes(rows[:, : HEAD_DIM // 2])
    s = nf.E4M3[rows[:, HEAD_DIM // 2:]].astype(np.float32)
    return (nf.E2M1[codes].astype(np.float32).reshape(-1, HEAD_DIM // BLOCK, BLOCK) * s[..., None]).reshape(-1, HEAD_DIM)


def _fp8_roundtrip(x: np.ndarray) -> np.ndarray:
    """E4M3 round-trip with no scale: saturate at +-448, round to nearest even (subnormals kept)."""
    a = np.clip(np.abs(np.asarray(x, np.float32)).astype(np.float64), 0, nf.E4M3_MAX)
    code = np.searchsorted(nf._E4M3_BOUNDS, a, side="left")
    code = np.where(np.isin(a, nf._E4M3_BOUNDS) & (code % 2 == 1), code + 1, code)
    return (np.sign(x) * nf.E4M3[code]).astype(np.float32)


def _bf16_roundtrip(x: np.ndarray) -> np.ndarray:
    u = np.asarray(x, np.float32).view(np.uint32).astype(np.uint64)
    rnd = ((u >> 16) & 1) + 0x7FFF
    return (((u + rnd) >> 16) << 16).astype(np.uint32).view(np.float32)


def roundtrip(x: np.ndarray, profile_id: str, *, rotation: str | None = None, is_key: bool = True) -> np.ndarray:
    """Quantize and dequantize [N,256] rows under a profile; returns values in the STORED (rotated) domain for keys.
    Use `roundtrip_attention_operands` when the rotation must be undone or applied to the query as well."""
    p = PROFILES[profile_id]
    x = np.asarray(x, np.float32)
    rot = (rotation or p.rotation) if is_key else "r0"
    xr = rotate(x, rot)
    if p.k_format == "bf16":
        return _bf16_roundtrip(xr)
    if p.k_format == "fp8_e4m3":
        return _fp8_roundtrip(xr)
    if p.scale_rule is None:
        raise KVPolicyError(f"{profile_id} has no concrete writer (hybrid or undefined)")
    _, _, dq = quantize_nvfp4_blocks(xr.reshape(-1, BLOCK), p.scale_rule)
    return dq.reshape(x.shape)


# ----------------------------------------------------------------------------------------------- fidelity
def attention_fidelity(q: np.ndarray, k: np.ndarray, v: np.ndarray, profile_id: str, *, rotation: str | None = None) -> dict:
    """Single-head attention [T,256] against the BF16-oracle (KV-0) output. q [Tq,256]; scores in float64.
    Query and key are rotated by the same orthonormal transform so q.k is preserved before quantization.
    SYNTHETIC-OR-CAPTURED INPUTS ONLY: callers must label the data source; this is not a real-weight result."""
    rot = rotation or PROFILES[profile_id].rotation
    scale = 1.0 / np.sqrt(HEAD_DIM)

    def run(qq, kk, vv):
        s = (qq.astype(np.float64) @ kk.astype(np.float64).T) * scale
        s -= s.max(axis=1, keepdims=True)
        p = np.exp(s)
        p /= p.sum(axis=1, keepdims=True)
        return s, p, p @ vv.astype(np.float64)

    s0, p0, o0 = run(q, _bf16_roundtrip(k), _bf16_roundtrip(v))
    qr = rotate(q, rot)
    s1, p1, o1 = run(qr, roundtrip(k, profile_id, rotation=rot), roundtrip(v, profile_id, is_key=False))
    kl = float(np.mean(np.sum(p0 * (np.log(p0 + 1e-300) - np.log(p1 + 1e-300)), axis=1)))
    return {"profile": profile_id, "rotation": rot, "output": nf.error_metrics(o0, o1),
            "logit_rmse": float(np.sqrt(np.mean(((s1 - s1.max(axis=1, keepdims=True)) -
                                                 (s0 - s0.max(axis=1, keepdims=True))) ** 2))),
            "attn_kl": kl, "top1_agreement": float(np.mean(p0.argmax(1) == p1.argmax(1)))}


def block_sse_comparison(x: np.ndarray, rotation: str = "r0") -> dict:
    """Per-block SSE of legacy vs f6 on [N,256] rows; f6 can never be worse per block by construction."""
    xr = rotate(np.asarray(x, np.float32), rotation).reshape(-1, BLOCK)
    out = {}
    for r in ("legacy", "f6"):
        _, sc, dq = quantize_nvfp4_blocks(xr, r)
        out[r] = {"sse": float(((xr.astype(np.float64) - dq) ** 2).sum()), "scale_codes": sc}
    take = float(np.mean(out["f6"]["scale_codes"] != out["legacy"]["scale_codes"]))
    return {"sse_legacy": out["legacy"]["sse"], "sse_f6": out["f6"]["sse"],
            "sse_ratio_f6_over_legacy": out["f6"]["sse"] / out["legacy"]["sse"] if out["legacy"]["sse"] else 1.0,
            "fraction_blocks_using_c4": take}


# ----------------------------------------------------------------------------------------------- capacity (calculated)
CONTEXTS = (16_384, 32_768, 131_072, 262_144, 524_288, 1_048_576)
INDEXER_BYTES_PER_CELL = 128              # FP32 pooled keys, 512 B per 4 cells, from the engine source (kv_alloc.IDX_BYTES_PER_CELL); calculated, not measured
LAYERS = FULL_ATTENTION_LAYERS


def kv_bytes_for(profile_id: str, positions: int) -> dict:
    """Calculated attention-KV plus indexer-key bytes for `positions` token positions. Basis: payload plus the engine's FP32
    indexer keys. The other engine allocations (MTP, rope tables, per-session regions) are in kv_alloc.py."""
    p = PROFILES[profile_id]
    kv = p.bytes_per_cell() * LAYERS * positions
    idx = INDEXER_BYTES_PER_CELL * LAYERS * positions
    return {"profile": profile_id, "positions": positions, "kv_bytes": kv, "indexer_bytes": idx,
            "total_gib": (kv + idx) / 2 ** 30, "basis": "theoretical bound"}


def capacity_matrix() -> list[dict]:
    return [kv_bytes_for(pid, n) for pid in ("KV-0", "KV-1", "KV-2", "KV-3") for n in CONTEXTS]
