#!/usr/bin/env python3
"""Independent CPU reference for the DFlash 2 first draft (numpy; written from the SpecForge reference modules, not from Basalt).
  dflash2_oracle.py fixtures --out DIR [--rows C] [--seed S] [--tap-rms R]
  dflash2_oracle.py forward  --fixture DIR [--out DIR] [--weights work/dflash2] [--target-dir work/models/radixark-nvfp4] [--float64]
  dflash2_oracle.py compare  --dump DIR [--tol 0.0078125]       oracle on a 0014 feature-dump call directory against the engine's stages
  dflash2_oracle.py attach-target --dump DIR --proposal-log FILE   put the verifier's rows of the window that checked this draft into meta.json
  dflash2_oracle.py replay --dump DIR [--dump DIR ...] --out JSON   the independent NumPy replay of a cell's captured first drafts (every call-* directory): oracle compare
                                                                 and candidate-definition replay per call; status `complete`, `partial` or `no_evidence` (written either way)
  dflash2_oracle.py replay-defs --dump DIR                      first proposals on each candidate feature definition vs target rows
  dflash2_oracle.py sensitivity --fixture DIR [--levels ...]    top-1 stability of the first proposal under tap noise
  dflash2_oracle.py selfcheck --out JSON                        fixtures, forward twice, float32 vs float64, sensitivity, on the real weights
  dflash2_oracle.py shift-scan --proposals 1,2,3 --target 9,1,2   proposal i against target row i + k, k = -3..3
What it computes, from SpecForge `DFlash2DraftModel` (commit 9d585d67; docs/DFLASH2_FEATURE_PATH_AUDIT.md has file:line):
  ctx = hidden_norm(fc(concat(taps)))            taps in target_layer_ids order, concatenated on the feature axis
  block of B rows at positions A .. A + B - 1:   slot 0 the anchor token's target embedding, slots 1.. the mask token's
  per layer: x += conv_out(attn(conv_in(input_layernorm(x)))) ; x += conv_out(mlp(conv_in(post_attention_layernorm(x))))
    attention: q from the block rows only; keys and values = k_proj / v_proj of ctx (context rows) then of the block rows;
    k_norm (per head, before RoPE), q_norm likewise, RoPE neox theta 1e7 over the whole head, GQA 16 / 2, scale head_dim^-0.5,
    visible = causal (qpos >= kpos) and |qpos - kpos| < window; the block's own rows are visible causally
    grouped causal conv (block-local, kernel 2): coefficients = base_kernel[side][tap] + kernel_projection(x_normed)[side][tap][group]
  final norm on slots 1 .. B - 1, logits through the TARGET head, top_k candidates per slot, selector greedy walk:
    score = unary_logit + (predecessor_codebook[prev] * hidden_projection(h)) . successor_codebook[candidate]
Stage names in STAGES order; the earliest stage whose error exceeds the tolerance is the earliest divergence.
Tolerance: BF16 has 8 bits of significand, so one rounding is up to 2^-8 relative and a stage of several roundings 2^-7; the default
is 2^-7 relative L2 error per stage, stated here because nothing else in the comparison is exact."""
import argparse
import json
import pathlib
import struct
import sys

import numpy as np

TOL_DEFAULT = 2.0 ** -7
SHIFTS = range(-3, 4)


# ---- stage schema -----------------------------------------------------------------------------------------------------------
def stage_names(layers):
    names = ["tap_norms", "fc_out", "hidden_norm_out"]
    for l in range(layers):
        names += [f"l{l}.{s}" for s in ("attn_norm", "attn_conv_in", "q", "attn_out", "x_attn", "mlp_norm", "mlp_conv_in", "ffn_out", "x_out")]
    return names + ["final_norm", "selector_h", "topk_ids", "topk_vals", "selector_scores", "path_ids", "first_token"]


ID_STAGES = ("topk_ids", "path_ids", "first_token")


# ---- primitives -------------------------------------------------------------------------------------------------------------
def rms_norm(x, w, eps):
    var = (x * x).mean(axis=-1, keepdims=True)
    return (x / np.sqrt(var + eps)) * w


def rope_tables(pos, head_dim, theta, dtype):
    inv = 1.0 / (np.asarray(theta, dtype=np.float64) ** (np.arange(0, head_dim, 2, dtype=np.float64) / head_dim))
    ang = np.asarray(pos, dtype=np.float64)[:, None] * inv[None, :]
    ang = np.concatenate([ang, ang], axis=-1)
    return np.cos(ang).astype(dtype), np.sin(ang).astype(dtype)


def apply_rope(x, cos, sin):
    """x [rows, heads, head_dim], neox (rotate_half) layout, cos/sin [rows, head_dim]."""
    h = x.shape[-1] // 2
    rot = np.concatenate([-x[..., h:], x[..., :h]], axis=-1)
    return x * cos[:, None, :] + rot * sin[:, None, :]


def head_rms_norm(x, w, eps):
    return rms_norm(x, w, eps)   # per head: normalises the last axis (head_dim)


def conv_coeffs(base, proj_out, side, taps, groups):
    """base [2, taps, H], proj_out [rows, 2 * taps * groups] -> [rows, taps, groups, group_size] coefficients for `side`."""
    rows = proj_out.shape[0]
    H = base.shape[-1]
    dyn = proj_out.reshape(rows, 2, taps, groups)[:, side]               # [rows, taps, groups]
    b = base[side].reshape(taps, groups, H // groups)                    # [taps, groups, group_size]
    return b[None] + dyn[..., None]


def grouped_conv(x, coef, taps, groups):
    """One block of rows: y_t = sum_tap coef[t, tap] * x_{t - tap} (zero before the block's first row), per group."""
    rows, H = x.shape
    xb = x.reshape(rows, groups, H // groups)
    out = coef[:, 0] * xb
    for tap in range(1, taps):
        shifted = np.zeros_like(xb)
        shifted[tap:] = xb[: rows - tap]
        out = out + coef[:, tap] * shifted
    return out.reshape(rows, H)


def visibility(q_pos, ctx_pos, window, causal=True):
    """Boolean [Q, C + Q]: context rows then the block's own rows. A key is visible when causal and within the window; the
    block's own rows are all in the block, so within it visibility is the causal one (SpecForge ContextBlocks + mask_mod)."""
    k_pos = np.concatenate([np.asarray(ctx_pos), np.asarray(q_pos)])
    qp, kp = np.asarray(q_pos)[:, None], k_pos[None, :]
    vis = np.ones((len(q_pos), len(k_pos)), dtype=bool)
    if causal:
        vis &= qp >= kp
    vis &= (qp - kp < window) & (qp - kp > -window)
    return vis


# ---- the drafter ------------------------------------------------------------------------------------------------------------
class Drafter:
    """Weights as arrays (float32 or float64), config as SpecForge's config.json. `tensors` maps checkpoint names to arrays;
    the codebooks may stay [vocab, rank] arrays of any float dtype (rows are gathered)."""

    def __init__(self, cfg, tensors, dtype=np.float32):
        self.cfg, self.t, self.dt = cfg, tensors, dtype
        dc = cfg["dflash_config"]
        self.H, self.L = cfg["hidden_size"], cfg["num_hidden_layers"]
        self.nh, self.nkv, self.hd = cfg["num_attention_heads"], cfg["num_key_value_heads"], cfg["head_dim"]
        self.B, self.mask_id = dc["block_size"], dc["mask_token_id"]
        self.taps, self.k_conv, self.group = len(dc["target_layer_ids"]), dc["conv_kernel_size"], dc["conv_group_size"]
        self.rank, self.top_k = dc["selector_rank"], dc["selector_top_k"]
        self.window, self.causal = cfg["sliding_window"], cfg["is_causal"]
        self.theta, self.eps = float(cfg["rope_theta"]), float(cfg["rms_norm_eps"])
        self.groups = self.H // self.group

    def w(self, name):
        return self.t[name].astype(self.dt, copy=False)

    @classmethod
    def from_checkpoint(cls, ckpt_dir, dtype=np.float32):
        d = pathlib.Path(ckpt_dir)
        cfg = json.loads((d / "config.json").read_text())
        with open(d / "model.safetensors", "rb") as f:
            (n,) = struct.unpack("<Q", f.read(8))
            head = json.loads(f.read(n))
            head.pop("__metadata__", None)
            base = 8 + n
            t = {}
            for name, h in head.items():
                f.seek(base + h["data_offsets"][0])
                u = np.frombuffer(f.read(h["data_offsets"][1] - h["data_offsets"][0]), dtype=np.uint16)
                a = (u.astype(np.uint32) << 16).view(np.float32).reshape(h["shape"])
                t[name] = a if "codebook" in name else a.astype(dtype)
        return cls(cfg, t, dtype)

    # one linear layer: weight [out, in]
    def lin(self, x, name):
        return x @ self.w(name).T

    def context(self, taps):
        """taps [C, taps, H] -> (fc_out, ctx)."""
        C = taps.shape[0]
        fc = self.lin(taps.reshape(C, self.taps * self.H).astype(self.dt), "fc.weight")
        return fc, rms_norm(fc, self.w("hidden_norm.weight"), self.eps)

    def layer_kv(self, ctx, l, ctx_pos):
        p = f"layers.{l}.self_attn."
        k = self.lin(ctx, p + "k_proj.weight").reshape(-1, self.nkv, self.hd)
        v = self.lin(ctx, p + "v_proj.weight").reshape(-1, self.nkv, self.hd)
        k = head_rms_norm(k, self.w(p + "k_norm.weight"), self.eps)
        cos, sin = rope_tables(ctx_pos, self.hd, self.theta, self.dt)
        return apply_rope(k, cos, sin), v

    def draft(self, taps, ctx_pos, anchor, embed, head, history=None, record=True, kv_prefix=None, act_round=None):
        """One first draft. taps [C, taps, H] float, ctx_pos [C] positions < the anchor's, anchor token id, embed [V, H]
        (target embedding rows), head [V, H] (target head). Returns (stages dict in STAGES order, proposals list of B - 1 ids).
        kv_prefix: optional {layer: (k, v, pos)} rows of draft K/V state held before ctx (positions all before ctx_pos)."""
        rnd = (lambda a: a) if act_round is None else act_round
        dt, B, H = self.dt, self.B, self.H
        ctx_pos = np.asarray(ctx_pos)
        A = int(ctx_pos[-1]) + 1 if len(ctx_pos) else 0
        q_pos = np.arange(A, A + B)
        S = {}
        S["tap_norms"] = np.linalg.norm(taps.astype(np.float64), axis=-1).astype(dt)
        fc, ctx = self.context(taps)
        S["fc_out"], S["hidden_norm_out"] = rnd(fc), rnd(ctx)
        x = np.stack([embed[anchor]] + [embed[self.mask_id]] * (B - 1)).astype(dt)
        cosq, sinq = rope_tables(q_pos, self.hd, self.theta, dt)
        n_rep = self.nh // self.nkv
        for l in range(self.L):
            p = f"layers.{l}."
            # attention sublayer
            xn = rnd(rms_norm(x, self.w(p + "input_layernorm.weight"), self.eps))
            S[f"l{l}.attn_norm"] = xn
            proj = self.lin(xn, p + "attention_conv.kernel_projection.weight")
            cin = grouped_conv(xn, conv_coeffs(self.w(p + "attention_conv.base_kernel"), proj, 0, self.k_conv, self.groups), self.k_conv, self.groups)
            cout = conv_coeffs(self.w(p + "attention_conv.base_kernel"), proj, 1, self.k_conv, self.groups)
            S[f"l{l}.attn_conv_in"] = rnd(cin)
            a = p + "self_attn."
            q = self.lin(cin, a + "q_proj.weight").reshape(B, self.nh, self.hd)
            kb = self.lin(cin, a + "k_proj.weight").reshape(B, self.nkv, self.hd)
            vb = self.lin(cin, a + "v_proj.weight").reshape(B, self.nkv, self.hd)
            q = apply_rope(head_rms_norm(q, self.w(a + "q_norm.weight"), self.eps), cosq, sinq)
            kb = apply_rope(head_rms_norm(kb, self.w(a + "k_norm.weight"), self.eps), cosq, sinq)
            S[f"l{l}.q"] = rnd(q)
            kc, vc = self.layer_kv(ctx, l, ctx_pos)
            kpos = list(ctx_pos)
            if kv_prefix and l in kv_prefix:
                kp, vp, pp = kv_prefix[l]
                kc, vc, kpos = np.concatenate([kp.astype(dt), kc]), np.concatenate([vp.astype(dt), vc]), list(pp) + kpos
            K, V = np.concatenate([kc, kb]), np.concatenate([vc, vb])
            vis = visibility(q_pos, kpos, self.window, self.causal)
            K, V = np.repeat(K, n_rep, axis=1), np.repeat(V, n_rep, axis=1)      # head h reads kv head h // n_rep
            sc = np.einsum("qhd,khd->hqk", q, K) * dt(self.hd ** -0.5)
            sc = np.where(vis[None], sc, -np.inf)
            sc = sc - sc.max(axis=-1, keepdims=True)
            pr = np.exp(sc)
            pr = pr / pr.sum(axis=-1, keepdims=True)
            att = np.einsum("hqk,khd->qhd", pr, V).reshape(B, self.nh * self.hd)
            ao = self.lin(att, a + "o_proj.weight")
            ao = grouped_conv(ao, cout, self.k_conv, self.groups)
            S[f"l{l}.attn_out"] = rnd(ao)
            x = rnd(x + ao)
            S[f"l{l}.x_attn"] = x
            # MLP sublayer
            xn = rnd(rms_norm(x, self.w(p + "post_attention_layernorm.weight"), self.eps))
            S[f"l{l}.mlp_norm"] = xn
            proj = self.lin(xn, p + "mlp_conv.kernel_projection.weight")
            cin = grouped_conv(xn, conv_coeffs(self.w(p + "mlp_conv.base_kernel"), proj, 0, self.k_conv, self.groups), self.k_conv, self.groups)
            cout = conv_coeffs(self.w(p + "mlp_conv.base_kernel"), proj, 1, self.k_conv, self.groups)
            S[f"l{l}.mlp_conv_in"] = rnd(cin)
            g, u = self.lin(cin, p + "mlp.gate_proj.weight"), self.lin(cin, p + "mlp.up_proj.weight")
            with np.errstate(over="ignore"):
                h = (g / (1.0 + np.exp(-g))) * u
            fo = grouped_conv(self.lin(h, p + "mlp.down_proj.weight"), cout, self.k_conv, self.groups)
            S[f"l{l}.ffn_out"] = rnd(fo)
            x = rnd(x + fo)
            S[f"l{l}.x_out"] = x
        fn = rnd(rms_norm(x[1:], self.w("norm.weight"), self.eps))
        S["final_norm"] = fn
        S["selector_h"] = rnd(self.lin(fn, "candidate_selector.hidden_projection.weight"))
        logits = head_logits(fn, head)                                       # [B - 1, V]
        k = min(self.top_k, logits.shape[1])
        ids = np.argsort(-logits, axis=1, kind="stable")[:, :k]
        vals = np.take_along_axis(logits, ids, axis=1)
        S["topk_ids"], S["topk_vals"] = ids.astype(np.int64), vals.astype(dt)
        pred_cb, succ_cb = self.t["candidate_selector.predecessor_codebook"], self.t["candidate_selector.successor_codebook"]
        prev, path, scores = anchor, [], []
        for i in range(B - 1):
            ctxv = pred_cb[prev].astype(dt) * S["selector_h"][i]
            sc = vals[i].astype(dt) + succ_cb[ids[i]].astype(dt) @ ctxv
            scores.append(sc)
            prev = int(ids[i][int(np.argmax(sc))])
            path.append(prev)
        S["selector_scores"], S["path_ids"] = np.stack(scores), np.array(path, dtype=np.int64)
        S["first_token"] = np.array(path[0], dtype=np.int64)
        return {n: S[n] for n in stage_names(self.L)}, path


def head_logits(h, head, chunk=16384):
    """h [rows, H] against head [V, H] (float array, or uint16 BF16 bits) in row chunks -> [rows, V]."""
    V = head.shape[0]
    out = np.empty((h.shape[0], V), dtype=h.dtype)
    for r in range(0, V, chunk):
        blk = head[r:r + chunk]
        if blk.dtype == np.uint16:
            blk = (blk.astype(np.uint32) << 16).view(np.float32)
        out[:, r:r + chunk] = h @ blk.astype(h.dtype, copy=False).T
    return out


# ---- target embedding and head from the target checkpoint ---------------------------------------------------------------------
class TargetTables:
    """BF16 embed_tokens (rows read on demand) and lm_head (bits kept as uint16, 1 GB) from the target checkpoint."""

    def __init__(self, target_dir):
        d = pathlib.Path(target_dir)
        wm = json.loads((d / "model.safetensors.index.json").read_text())["weight_map"]
        self.embed_name, self.head_name = "model.language_model.embed_tokens.weight", "lm_head.weight"
        self.paths = {n: d / wm[n] for n in (self.embed_name, self.head_name)}
        self.hdr = {}
        for n, p in self.paths.items():
            with open(p, "rb") as f:
                (k,) = struct.unpack("<Q", f.read(8))
                h = json.loads(f.read(k))
                self.hdr[n] = (h[n], 8 + k)
        self._head = None

    def _read(self, name, row0=0, rows=None):
        h, base = self.hdr[name]
        V, K = h["shape"]
        rows = V - row0 if rows is None else rows
        with open(self.paths[name], "rb") as f:
            f.seek(base + h["data_offsets"][0] + row0 * K * 2)
            return np.frombuffer(f.read(rows * K * 2), dtype=np.uint16).reshape(rows, K)

    def embed_rows(self, ids, dtype=np.float32):
        out = {}
        for i in set(int(x) for x in ids):
            out[i] = (self._read(self.embed_name, i, 1)[0].astype(np.uint32) << 16).view(np.float32).astype(dtype)
        return _RowMap(out)

    def head(self):
        if self._head is None:
            self._head = self._read(self.head_name)
        return self._head


class _RowMap:
    def __init__(self, rows):
        self.rows = rows

    def __getitem__(self, i):
        return self.rows[int(i)]


# ---- fixtures ---------------------------------------------------------------------------------------------------------------
def make_fixture(cfg, rows=64, seed=0, tap_rms=1.0, vocab=None, p0=100, anchor=None):
    """Deterministic inputs: taps [rows, T, H] (normal, per-tap scale rising with depth), positions p0 .. p0 + rows - 1, a token
    history ending at the anchor, the draft attention mask, selector inputs (anchor id as the first predecessor), and a draft K/V
    prefix (rows before the context, positions p0 - 8 .. p0 - 1) so the ring state is exercised too."""
    rng = np.random.default_rng(seed)
    H, T, V = cfg["hidden_size"], len(cfg["dflash_config"]["target_layer_ids"]), vocab or cfg["vocab_size"]
    taps = (rng.standard_normal((rows, T, H)) * tap_rms * (1.0 + 0.25 * np.arange(T))[None, :, None]).astype(np.float32)
    ctx_pos = np.arange(p0, p0 + rows, dtype=np.int64)
    A = int(ctx_pos[-1]) + 1
    hist = rng.integers(0, V, size=A, dtype=np.int64)
    mask_id = cfg["dflash_config"]["mask_token_id"]
    hist = np.where(hist == mask_id, 0, hist)
    anc = int(hist[-1]) if anchor is None else int(anchor)
    hist[-1] = anc
    B = cfg["dflash_config"]["block_size"]
    from_pos = np.arange(A, A + B, dtype=np.int64)
    vis = visibility(from_pos, ctx_pos, cfg["sliding_window"], cfg["is_causal"])
    nkv, hd = cfg["num_key_value_heads"], cfg["head_dim"]
    pre_pos = np.arange(p0 - 8, p0, dtype=np.int64)
    kv = {f"kv{l}_{w}": rng.standard_normal((8, nkv, hd)).astype(np.float32) * 0.5 for l in range(cfg["num_hidden_layers"]) for w in "kv"}
    return {"taps": taps, "ctx_pos": ctx_pos, "anchor": np.array(anc), "history": hist, "block_pos": from_pos, "mask": vis,
            "kv_prefix_pos": pre_pos, **kv}


def save_fixture(fx, d, cfg=None):
    d = pathlib.Path(d)
    d.mkdir(parents=True, exist_ok=True)
    np.savez(d / "fixture.npz", **fx)
    (d / "fixture.json").write_text(json.dumps({"rows": int(fx["taps"].shape[0]), "anchor": int(fx["anchor"]),
                                                "first_pos": int(fx["ctx_pos"][0]), "anchor_pos": int(fx["block_pos"][0])}, indent=1) + "\n")


def load_fixture(d):
    z = np.load(pathlib.Path(d) / "fixture.npz")
    return {k: z[k] for k in z.files}


def kv_prefix_of(fx, layers):
    if "kv0_k" not in fx:
        return None
    return {l: (fx[f"kv{l}_k"], fx[f"kv{l}_v"], list(fx["kv_prefix_pos"])) for l in range(layers)}


# ---- comparison -------------------------------------------------------------------------------------------------------------
def rel_err(a, b):
    a, b = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    den = np.linalg.norm(b)
    return float(np.linalg.norm(a - b) / den) if den > 0 else float(np.linalg.norm(a - b))


def compare_stages(ref, got, tol=TOL_DEFAULT, layers=5):
    """Per stage (STAGES order): norms, max abs, relative error, verdict; id stages report agreement. earliest = first stage over
    tolerance (float) or with any disagreement (ids), or None. Stages missing from `got` are reported as `absent`, not as passing."""
    rows, earliest = [], None
    for n in stage_names(layers):
        if n not in ref:
            continue
        if n not in got:
            rows.append({"stage": n, "verdict": "absent"})
            continue
        a, b = np.asarray(got[n]), np.asarray(ref[n])
        if n in ID_STAGES:
            same = bool(a.shape == b.shape and (a == b).all())
            agree = float((a == b).mean()) if a.shape == b.shape else 0.0
            r = {"stage": n, "agreement": agree, "verdict": "ok" if same else "diverged"}
        elif a.shape != b.shape:
            r = {"stage": n, "verdict": "diverged", "shape_ref": list(b.shape), "shape_got": list(a.shape)}
        else:
            e = rel_err(a, b)
            r = {"stage": n, "norm_ref": float(np.linalg.norm(b.astype(np.float64))), "norm_got": float(np.linalg.norm(a.astype(np.float64))),
                 "max_abs": float(np.abs(a.astype(np.float64) - b.astype(np.float64)).max()) if a.size else 0.0, "rel_err": e,
                 "verdict": "ok" if e <= tol else "diverged"}
        if r["verdict"] == "diverged" and earliest is None:
            earliest = n
        rows.append(r)
    topk = None
    if "topk_ids" in ref and "topk_ids" in got and np.asarray(ref["topk_ids"]).shape == np.asarray(got["topk_ids"]).shape:
        ra, ga = np.asarray(ref["topk_ids"]), np.asarray(got["topk_ids"])
        topk = float(np.mean([len(set(x.tolist()) & set(y.tolist())) / len(x) for x, y in zip(ra, ga)]))
    return {"stages": rows, "earliest_divergence": earliest, "topk_overlap": topk, "tolerance_rel": tol,
            "first_token": {"ref": int(np.asarray(ref["first_token"])), "got": int(np.asarray(got["first_token"]))} if "first_token" in got else None}


def shift_scan(proposals, target):
    """Agreement of proposal i with target row i + k for k in -3..3. Row i of `target` is the target's argmax after the i-th
    token of the window (so proposal i, the token at window offset i + 1, is verified against target[i], shift 0)."""
    out = {}
    for k in SHIFTS:
        pairs = [(p, target[i + k]) for i, p in enumerate(proposals) if 0 <= i + k < len(target)]
        out[k] = {"pairs": len(pairs), "agree": sum(1 for p, t in pairs if p == t),
                  "rate": (sum(1 for p, t in pairs if p == t) / len(pairs)) if pairs else 0.0}
    return out


# ---- CLI --------------------------------------------------------------------------------------------------------------------
def bf16_round(a):
    u = np.asarray(a, dtype=np.float32).view(np.uint32)
    return (((u + 0x7FFF + ((u >> 16) & 1)) & 0xFFFF0000).astype(np.uint32)).view(np.float32)


def load_world(args, dtype):
    dr = Drafter.from_checkpoint(args.weights, dtype)
    tt = TargetTables(args.target_dir)
    return dr, tt


def run_forward(dr, tt, fx, taps=None, act_round=None):
    anchor = int(fx["anchor"])
    emb = tt.embed_rows([anchor, dr.mask_id], dr.dt)
    return dr.draft(fx["taps"] if taps is None else taps, fx["ctx_pos"], anchor, emb, tt.head(), kv_prefix=kv_prefix_of(fx, dr.L), act_round=act_round)


def save_stages(S, d):
    d = pathlib.Path(d)
    d.mkdir(parents=True, exist_ok=True)
    np.savez(d / "stages.npz", **S)


# ---- the 0014 feature dump (one directory per draft call) --------------------------------------------------------------------
# meta.json   {"anchor": id, "anchor_pos": A, "ctx_positions": [...], "target_rows": [verifier argmax per row of the window that follows],
#              "weights": {...}, "tap_layers": [...]}
# taps_<def>.npy       float32 [C, taps, H]; def `engine` is what the engine feeds fc; the others are candidate definitions (below)
# stages_engine/<stage>.npy   the engine's intermediates under this module's stage names (stage_names order)
# Candidate definitions the dump carries besides `engine` (the layer l + 1 attention-half read's mixed rows): `mixed_rmsnorm` (those rows
# RMS-normalised without weight), `stream_mean` (the mean of the four hyper-connection streams after layer l's write, the definition
# upstream used until 891bfb62), `stream0` (stream 0 alone).
def load_dump(d):
    d = pathlib.Path(d)
    meta = json.loads((d / "meta.json").read_text())
    taps = {f.stem[len("taps_"):]: np.load(f) for f in sorted(d.glob("taps_*.npy"))}
    sd = d / "stages_engine"
    stages = {f.stem: np.load(f) for f in sorted(sd.glob("*.npy"))} if sd.is_dir() else {}
    return meta, taps, stages


def compare_dump(dr, tt, dump, tol=TOL_DEFAULT):
    """The oracle on the dump's `engine` taps against the engine's own stages; earliest divergence among the stages the engine dumped."""
    meta, taps, stages = load_dump(dump)
    fx = {"taps": taps["engine"], "ctx_pos": np.array(meta["ctx_positions"]), "anchor": np.array(meta["anchor"])}
    S, _ = run_forward(dr, tt, fx)
    rep = compare_stages(S, stages, tol, dr.L)
    rep["stages_in_dump"] = sorted(stages)
    return rep


def derive_defs(taps_engine, eps=1e-6):
    """Candidate feature definitions computable from the engine's own taps: `mixed_rmsnorm` is each tap row RMS-normalised without weight
    (the read's mixed rows as a layer's input norm would see them). The stream-mean definition needs the hyper-connection streams and is
    not derivable here."""
    t = taps_engine.astype(np.float64)
    return {"mixed_rmsnorm": (t / np.sqrt((t * t).mean(axis=-1, keepdims=True) + eps)).astype(np.float32)}


def attach_target(dump, proposal_log):
    """meta.json gets target_rows / sampled from the proposal-log window that verified this call's draft: same position and anchor, and
    the same proposals (the window verifies exactly what the drafter proposed, unless prompt lookup replaced them: then it is not attached)."""
    d = pathlib.Path(dump)
    meta = json.loads((d / "meta.json").read_text())
    hit = None
    for line in pathlib.Path(proposal_log).read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        if r.get("pos") == meta["anchor_pos"] and r.get("anchor") == meta["anchor"] and r.get("proposals", [])[:len(meta["proposals"])] == meta["proposals"][:len(r.get("proposals", []))]:
            hit = r
            break
    if hit is None:
        return False
    meta["target_rows"], meta["sampled"], meta["verified_by_window"] = hit["target_rows"], hit["sampled"], hit["window"]
    (d / "meta.json").write_text(json.dumps(meta, indent=1) + "\n")
    return True


def replay_defs(dr, tt, dump):
    """First drafts on every candidate feature definition in the dump, against the target's argmax rows of the verifying window."""
    meta, taps, _ = load_dump(dump)
    target = meta["target_rows"]
    taps = dict(taps)
    for k, v in derive_defs(taps["engine"]).items():
        taps.setdefault(k, v)
    out = {}
    for name, t in taps.items():
        fx = {"taps": t, "ctx_pos": np.array(meta["ctx_positions"]), "anchor": np.array(meta["anchor"])}
        _, p = run_forward(dr, tt, fx)
        out[name] = {"proposals": p, "target_rows": list(target[:len(p)]), "agree": sum(1 for x, y in zip(p, target) if x == y),
                     "first_matches": bool(p and target and p[0] == target[0]), "shift_scan": shift_scan(p, target)}
    return out


REPLAY_SCHEMA = "foxfire-dflash2-replay-v1"
def dump_calls(root):
    """The 0014 call directories under a cell's dump root (call-0, call-1, ...) in call order; a root that is itself a call directory counts as one."""
    root = pathlib.Path(root)
    if (root / "meta.json").is_file():
        return [root]
    calls = [d for d in root.glob("call-*") if d.is_dir()] if root.is_dir() else []
    return sorted(calls, key=lambda d: int(d.name.split("-", 1)[1]) if d.name.split("-", 1)[1].isdigit() else 1 << 30)
def replay(dr, tt, dump_roots, tol=TOL_DEFAULT):
    """The independent NumPy replay of captured first drafts. Per call: oracle stages against the engine's (`compare_dump`), and, when the verifying window's target rows
    are attached, the first proposals on every candidate feature definition (`replay_defs`). A call without meta.json or engine taps is `unreadable`, never skipped.
    status: complete (every call replayed), partial (some calls unreadable), no_evidence (no call directory at all: the dump was never written)."""
    calls, n_ok = [], 0
    roots = [str(r) for r in dump_roots]
    for root in dump_roots:
        for d in dump_calls(root):
            rec = {"call": str(d)}
            try:
                rep = compare_dump(dr, tt, d, tol)
                rec.update(earliest_divergence=rep["earliest_divergence"], stages_in_dump=rep["stages_in_dump"])
                meta = json.loads((d / "meta.json").read_text())
                if meta.get("target_rows"):
                    rd = replay_defs(dr, tt, d)
                    rec["defs"] = {k: {"agree": v["agree"], "first_matches": v["first_matches"], "proposals": [int(x) for x in v["proposals"]]} for k, v in rd.items()}
                else:
                    rec["defs"] = None
                    rec["note"] = "no target rows attached (attach-target with the proposal log first): stage comparison only"
                rec["status"] = "replayed"
                n_ok += 1
            except (OSError, KeyError, ValueError) as e:
                rec.update(status="unreadable", error=f"{type(e).__name__}: {e}")
            calls.append(rec)
    status = "no_evidence" if not calls else ("complete" if n_ok == len(calls) else "partial")
    return {"schema": REPLAY_SCHEMA, "status": status, "dump_roots": roots, "calls": calls, "tolerance": tol,
            "earliest_divergence": next((c["earliest_divergence"] for c in calls if c.get("earliest_divergence")), None),
            "implementation": "tools/wildfire/dflash2_oracle.py (NumPy, from the SpecForge reference modules; independent of the engine)"}
def selfcheck(a):
    """The oracle on the real checkpoint with a deterministic synthetic fixture: finite per-stage norms, bit-identical reruns,
    float32 against float64 per stage, and the first proposal's stability under tap noise. Synthetic taps carry no meaning for
    acceptance; they show the code runs, is deterministic and is numerically self-consistent. Real taps need the F-02 dump."""
    dr32, tt = load_world(a, np.float32)
    dr64 = Drafter.from_checkpoint(a.weights, np.float64)
    cfg = dr32.cfg
    fx = make_fixture(cfg, a.rows, a.seed, a.tap_rms)
    S1, p1 = run_forward(dr32, tt, fx)
    S2, p2 = run_forward(dr32, tt, fx)
    S64, p64 = run_forward(dr64, tt, fx)
    stages = []
    for n in stage_names(dr32.L):
        v = np.asarray(S1[n])
        stages.append({"stage": n, "shape": list(v.shape), "norm": float(np.linalg.norm(v.astype(np.float64))),
                       "finite": bool(np.isfinite(v.astype(np.float64)).all()), "rerun_identical": bool(np.array_equal(v, S2[n])),
                       "rel_err_f32_vs_f64": 0.0 if n in ID_STAGES else rel_err(v, S64[n])})
    rng = np.random.default_rng(a.seed)
    sens = []
    for lvl in (0.01, 0.03, 0.1, 0.3):
        for kind in ("multiplicative", "additive"):
            first = full = 0
            for _ in range(4):
                n = rng.standard_normal(fx["taps"].shape).astype(np.float32)
                t = fx["taps"] * (1 + lvl * n) if kind == "multiplicative" else fx["taps"] + lvl * np.sqrt((fx["taps"] ** 2).mean(-1, keepdims=True)) * n
                _, p = run_forward(dr32, tt, fx, taps=t.astype(np.float32))
                first += int(p[0] == p1[0])
                full += sum(int(x == y) for x, y in zip(p, p1))
            sens.append({"noise": kind, "rel_rms": lvl, "trials": 4, "first_token_stable": first / 4, "path_tokens_stable": full / (4 * len(p1))})
    rec = {"fixture": {"rows": a.rows, "seed": a.seed, "tap_rms": a.tap_rms, "anchor": int(fx["anchor"]), "anchor_pos": int(fx["block_pos"][0])},
           "head": "target lm_head, BF16 (work/models/radixark-nvfp4)", "embedding": "target embed_tokens, BF16",
           "stages": stages, "proposals_f32": p1, "proposals_f64": p64, "rerun_identical": p1 == p2,
           "all_finite": all(s["finite"] for s in stages), "max_rel_err_f32_vs_f64": max(s["rel_err_f32_vs_f64"] for s in stages),
           "sensitivity_synthetic_taps": sens,
           "caveat": "synthetic Gaussian taps: the proposals are not meaningful predictions; sensitivity here is of the drafter's own "
                     "arithmetic to tap noise on a random input, not on real target features (needs the F-02 dump)"}
    if a.out:
        pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        pathlib.Path(a.out).write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
    print(f"selfcheck: finite={rec['all_finite']} rerun_identical={rec['rerun_identical']} max_rel_err_f32_vs_f64={rec['max_rel_err_f32_vs_f64']:.3g} proposals={p1}")
    return 0 if rec["all_finite"] and rec["rerun_identical"] else 1


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    root = pathlib.Path(__file__).resolve().parents[2]
    for n in ("fixtures", "forward", "compare", "replay", "replay-defs", "attach-target", "sensitivity", "shift-scan", "selfcheck"):
        s = sub.add_parser(n)
        s.add_argument("--weights", default=str(root / "work" / "dflash2"))
        s.add_argument("--target-dir", default=str(root / "work" / "models" / "radixark-nvfp4"))
        s.add_argument("--fixture")
        s.add_argument("--dump", action="append" if n == "replay" else "store")
        s.add_argument("--out")
        s.add_argument("--rows", type=int, default=64)
        s.add_argument("--seed", type=int, default=0)
        s.add_argument("--tap-rms", type=float, default=1.0)
        s.add_argument("--tol", type=float, default=TOL_DEFAULT)
        s.add_argument("--float64", action="store_true")
        s.add_argument("--levels", default="0.01,0.03,0.1,0.3")
        s.add_argument("--trials", type=int, default=4)
        s.add_argument("--proposals")
        s.add_argument("--proposal-log")
        s.add_argument("--target")
    a = ap.parse_args(argv)
    dtype = np.float64 if a.float64 else np.float32
    if a.cmd == "shift-scan":
        p, t = [int(x) for x in a.proposals.split(",")], [int(x) for x in a.target.split(",")]
        for k, v in shift_scan(p, t).items():
            print(f"shift {k:+d}: {v['agree']}/{v['pairs']}")
        return 0
    if a.cmd == "fixtures":
        cfg = json.loads((pathlib.Path(a.weights) / "config.json").read_text())
        save_fixture(make_fixture(cfg, a.rows, a.seed, a.tap_rms), a.out)
        print(f"fixtures: wrote {a.out}")
        return 0
    if a.cmd == "attach-target":
        ok = attach_target(a.dump, a.proposal_log)
        print("attached" if ok else "no window in the proposal log verified this draft")
        return 0 if ok else 1
    if a.cmd == "selfcheck":
        return selfcheck(a)
    if a.cmd == "replay":
        if not a.dump or not a.out:
            print("replay: --dump and --out are required", file=sys.stderr)
            return 2
        if not any(dump_calls(d) for d in a.dump):            # nothing to replay: the result is written without loading weights
            doc = replay(None, None, [pathlib.Path(d) for d in a.dump], a.tol)
        else:
            dr, tt = load_world(a, dtype)
            doc = replay(dr, tt, [pathlib.Path(d) for d in a.dump], a.tol)
        pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        pathlib.Path(a.out).write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
        print(f"replay: status={doc['status']} calls={len(doc['calls'])} earliest_divergence={doc['earliest_divergence']}")
        return 0 if doc["status"] == "complete" else 1
    dr, tt = load_world(a, dtype)
    if a.cmd == "forward":
        fx = load_fixture(a.fixture)
        S, path = run_forward(dr, tt, fx)
        for n, v in S.items():
            v = np.asarray(v)
            print(f"{n:24s} shape={str(list(v.shape)):14s} norm={float(np.linalg.norm(v.astype(np.float64))):.6g} finite={bool(np.isfinite(v.astype(np.float64)).all())}")
        print("proposals:", path)
        if a.out:
            save_stages(S, a.out)
        return 0
    if a.cmd == "sensitivity":
        fx = load_fixture(a.fixture)
        base, bpath = run_forward(dr, tt, fx)
        rng = np.random.default_rng(a.seed)
        rows = []
        for lvl in [float(x) for x in a.levels.split(",")]:
            for kind in ("multiplicative", "additive"):
                first = full = 0
                for _ in range(a.trials):
                    n = rng.standard_normal(fx["taps"].shape).astype(np.float32)
                    t = fx["taps"] * (1 + lvl * n) if kind == "multiplicative" else fx["taps"] + lvl * np.sqrt((fx["taps"] ** 2).mean(-1, keepdims=True)) * n
                    _, p = run_forward(dr, tt, fx, taps=t.astype(np.float32))
                    first += int(p[0] == bpath[0])
                    full += sum(int(x == y) for x, y in zip(p, bpath))
                rows.append({"noise": kind, "rel_rms": lvl, "first_token_stable": first / a.trials, "path_tokens_stable": full / (a.trials * len(bpath))})
                print(rows[-1])
        if a.out:
            pathlib.Path(a.out).write_text(json.dumps({"baseline_path": bpath, "rows": rows}, indent=1) + "\n")
        return 0
    if a.cmd == "compare":
        rep = compare_dump(dr, tt, a.dump, a.tol)
        print(json.dumps(rep, indent=1))
        print("earliest divergence:", rep["earliest_divergence"])
        if a.out:
            pathlib.Path(a.out).write_text(json.dumps(rep, indent=1) + "\n")
        return 0
    if a.cmd == "replay-defs":
        res = replay_defs(dr, tt, a.dump)
        for name, r in res.items():
            print(name, r["agree"], "of", len(r["proposals"]))
        if a.out:
            pathlib.Path(a.out).write_text(json.dumps(res, indent=1) + "\n")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
