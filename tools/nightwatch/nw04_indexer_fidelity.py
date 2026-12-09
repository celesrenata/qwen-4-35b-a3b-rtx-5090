#!/usr/bin/env python3
"""NW-04: sparse-indexer operand formats on captured (or synthetic) tensors, CPU only.

Qwen4 indexer (docs/SPEC_FP8_INDEXER.md): score(q, b) = sum over 4 heads of relu(q_h . k_b), idx_dim 128, one pooled FP32 key row per block
of 4 cells, the top 2,048 blocks are kept. This script scores the same operands under different storage formats and reports what the
selection sees: score error, top-K overlap, the reference cutoff margin, the reference members that sit within the error band of the
cutoff, and the retention of planted or captured "important" blocks.

Input: --npz FILE with q [T, 4, 128] float32 (the query as the scoring kernel reads it), k [N, 128] float32 (pooled keys as stored, FP32),
optional nbid [T] int64 (completed blocks each query may see; blocks at or past it are masked), optional need [M] int64 (indices of blocks that must be selected). Without --npz a synthetic set is generated and every number is tagged [S]:
it is not Qwen4 data and says nothing about Qwen4 selection quality. It exists to validate the harness and to show how the formats rank.

Key formats: fp32 | fp8 (E4M3, no scale: the engine's --indexer-fp8) | fp8s (E4M3 with one FP32 scale per row) | nvfp4 (E2M1, E4M3 scale per 16,
amax/6) | nvfp4_f6 (Four Over Six: amax/4 candidate kept when its block SSE is strictly lower).
Query formats: fp32 | fp8 | nvfp4_f6 | mxfp4 (E2M1, UE8M0 power-of-two scale per 32, as DeepSeek's pack_q_group32 rounds) .
The engine stores keys after RoPE on 64 of the 128 dims, NOT after a Hadamard, so the unrotated rows are the as-stored baseline. --rotate (the "rot=True" rows) applies an extra orthonormal 128-point Hadamard to q and k (q.k is unchanged in exact arithmetic) and quantizes in that domain; it is a candidate transform that would need a matching writer and query path, not what the engine does today.
"""
import argparse, json, pathlib, sys
import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
from quantize import kv_profiles as kp, nvfp4_ref as nf   # noqa: E402

D, H = 128, 4


def fp8(x): return kp._fp8_roundtrip(x)


def fp8s(x):
    s = np.maximum(np.abs(x).max(axis=-1, keepdims=True), 1e-30) / np.float32(448.0)
    return (fp8(x / s) * s).astype(np.float32)


def nv(x, rule):
    shp = x.shape
    _, _, dq = kp.quantize_nvfp4_blocks(np.ascontiguousarray(x.reshape(-1, 16), np.float32), rule)
    return dq.reshape(shp)


def mx(x):
    xb = x.reshape(-1, 32)
    a = np.maximum(np.abs(xb).max(axis=1, keepdims=True), 6 * 1.1754943508222875e-38)
    s = (2.0 ** np.ceil(np.log2(a / 6.0))).astype(np.float32)
    t = np.clip(xb / s, -6, 6)
    mag = nf.e2m1_encode_magnitude(np.abs(t))
    dq = np.where(np.signbit(t), -1, 1) * nf.E2M1[mag].astype(np.float32) * s
    return dq.reshape(x.shape).astype(np.float32)


KEY = {"fp32": lambda x: x, "fp8": fp8, "fp8s": fp8s, "nvfp4": lambda x: nv(x, "legacy"), "nvfp4_f6": lambda x: nv(x, "f6")}
QRY = {"fp32": lambda x: x, "fp8": fp8, "nvfp4_f6": lambda x: nv(x, "f6"), "mxfp4": mx}
# bytes per pooled block (4 cells) of 128 values, with scales, and padded to 16 B chunks for cp.async
BYTES = {"fp32": (512, 512), "fp8": (128, 128), "fp8s": (132, 144), "nvfp4": (72, 80), "nvfp4_f6": (72, 80)}


def synth(T, N, K, seed):
    r = np.random.default_rng(seed)
    ch = np.exp(r.normal(0, 0.5, D)).astype(np.float32)
    out = r.choice(D, 4, replace=False); ch[out] *= 6.0
    k = (r.normal(0, 1, (N, D)) * ch).astype(np.float32)
    q = (r.normal(0, 1, (T, H, D)) * ch).astype(np.float32)
    need = r.choice(N, 16, replace=False)
    base = scores(q, k)
    cut = np.sort(base, axis=1)[:, -K]
    tgt = np.linspace(0.97, 1.12, len(need))   # planted blocks: head-0 direction of token i % T, graded from just below the cutoff to just above
    for i, b in enumerate(need):
        t = i % T
        cur = base[t, b]
        beta = max(0.0, (tgt[i] * cut[t] - cur) / float((q[t, 0] ** 2).sum()))
        k[b] = (k[b] + beta * q[t, 0]).astype(np.float32)
    return q, k, need


def scores(q, k, nbid=None):
    s = np.maximum(np.einsum("thd,nd->thn", q, k, optimize=True), 0.0).sum(axis=1)
    if nbid is not None:
        s = np.where(np.arange(k.shape[0])[None, :] < np.asarray(nbid)[:, None], s, -np.inf)
    return s


def run(q, k, need, K, kfmt, qfmt, rotate, nbid=None):
    if rotate:
        q, k = kp._wht(q, D), kp._wht(k, D)
    ref = scores(q, k, nbid)
    qq = QRY[qfmt](q.reshape(-1, D)).reshape(q.shape)
    kk = KEY[kfmt](k)
    s = scores(qq, kk, nbid)
    fin = np.isfinite(ref)
    with np.errstate(invalid="ignore"):
        err = np.where(fin, s - ref, 0.0)
    out = {"rel_rms": float(np.sqrt((err[fin] ** 2).mean()) / (np.sqrt((ref[fin] ** 2).mean()) + 1e-30))}
    ov, margin, risk, keep = [], [], [], []
    for t in range(ref.shape[0]):
        o = np.argsort(-ref[t]); top = o[:K]
        cut, nxt = ref[t][o[K - 1]], ref[t][o[K]]
        topv = np.argpartition(-s[t], K - 1)[:K]
        ov.append(len(np.intersect1d(top, topv)) / K)
        margin.append(float(cut - nxt))
        band = 2.0 * float(np.sqrt((err[t][fin[t]] ** 2).mean()))
        risk.append(float(np.mean(ref[t][top] < cut + band)))
        if need is not None and len(need):
            nd = need[t::ref.shape[0]]   # the needles planted for this token (all of them when captured data has one token)
            nd = nd[np.isin(nd, top)]   # needles the reference selects; retention is the share of those the variant keeps
            if len(nd): keep.append(float(np.isin(nd, topv).mean()))
    out.update(topk_overlap_mean=float(np.mean(ov)), topk_overlap_min=float(np.min(ov)), ref_cutoff_gap_mean=float(np.mean(margin)),
               ref_members_within_2rms_of_cutoff=float(np.mean(risk)))
    if keep: out["needle_retention_mean"] = float(np.mean(keep)); out["needle_retention_min"] = float(np.min(keep))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--npz"); ap.add_argument("--tokens", type=int, default=4); ap.add_argument("--blocks", type=int, default=65536)
    ap.add_argument("--topk", type=int, default=512, help="blocks kept: 512 (2,048 cells), 1,024 with the FP8 budget multiplier 2"); ap.add_argument("--seed", type=int, default=20261209); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.npz:
        z = np.load(a.npz); q, k, need = z["q"].astype(np.float32), z["k"].astype(np.float32), (z["need"] if "need" in z else None); nbid = z["nbid"] if "nbid" in z else None; tag = "captured"
    else:
        q, k, need = synth(a.tokens, a.blocks, a.topk, a.seed); nbid = None; tag = "[S] synthetic: not Qwen4 data"
    rows = []
    combos = [(kf, "fp32") for kf in KEY] + [("nvfp4_f6", qf) for qf in ("fp8", "nvfp4_f6", "mxfp4")] + [("nvfp4", "nvfp4_f6")]
    for rot in (False, True):
        for kf, qf in combos:
            r = run(q, k, need, a.topk, kf, qf, rot, nbid); r.update(key=kf, query=qf, rotate=rot); rows.append(r)
            print("%-9s q=%-8s rot=%-5s rel_rms %.4f  overlap mean %.4f min %.4f  at-risk %.4f%s" % (kf, qf, rot, r["rel_rms"], r["topk_overlap_mean"],
                  r["topk_overlap_min"], r["ref_members_within_2rms_of_cutoff"], ("  needles %.3f" % r["needle_retention_mean"]) if "needle_retention_mean" in r else ""), flush=True)
    mem = {f: {"bytes_per_block": b[0], "padded_bytes_per_block": b[1], "bytes_per_position_layer": b[0] / 4, "bytes_per_position_10_layers": 10 * b[0] / 4,
               "padded_bytes_per_position_10_layers": 10 * b[1] / 4} for f, b in BYTES.items()}
    json.dump({"data": tag, "T": int(q.shape[0]), "N": int(k.shape[0]), "topk": a.topk, "rows": rows, "memory": mem}, open(a.out, "w"), indent=1)
    print("memory per position over 10 layers (B): " + ", ".join(f"{f} {m['bytes_per_position_10_layers']:.0f} ({m['padded_bytes_per_position_10_layers']:.0f} padded)" for f, m in mem.items()))


if __name__ == "__main__":
    main()
