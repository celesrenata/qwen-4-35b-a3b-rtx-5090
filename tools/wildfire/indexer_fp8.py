#!/usr/bin/env python3
"""FP8 sparse-indexer key storage: CPU reference and block-set retrieval metrics (FEAT-007 step 4; docs/SPEC_FP8_INDEXER.md, docs/HAWKEYE_ALLOCATION.md).
EVIDENCE CLASS: SYNTHETIC. The Q/K generated here are not Qwen4 activations. The numbers show that the arithmetic and the metrics work and how the
storage variants rank on controlled outlier structure; they are not a production quality claim and must not be cited as one.

What is modelled (the engine's indexer, UPSTREAM bd262913, kernels/qsa_select.cu, native_qsa_indexer_body.inc):
  keys   one pooled FP32 row of idx_dim = 128 values per block of idx_block = 4 cells (rms-normed, gamma, rotary on 64 dims)
  query  idx_q_heads = 4 rows of 128 per decode step
  score  logit[b] = sum_h relu(dot(K[b], q[h]))         (qsa.hpp:254; the divisor does not change the order)
  select the idx_top_k = 2,048 CELLS (layout.hpp: "the indexer's budget in cells") = 512 blocks of 4, plus the incomplete tail
Storage variants (key rows only; the query stays FP32, dequantization in registers, FP32 accumulation, Top-K kernels untouched):
  fp32      the engine today (512 B per block)
  row       E4M3 codes + one FP32 scale per row, scale = amax / 448 (132 B per block; docs/SPEC_FP8_INDEXER.md)
  g32       E4M3 codes + one FP32 scale per 32 values, four per row (144 B per block; the spec's fallback)
  unscaled  E4M3 codes of the row as it is, clamped to +-448, no scale (128 B per block; what FreeToken PR 981 stores)
  q_fp8     (flag) the query is rounded to E4M3 as well, unscaled (FreeToken PR 981 scores FP8 x FP8); not the spec's first variant
Metrics per layer: recall of the FP32 top-k block set (|A & B| / |A|) and Jaccard (|A & B| / |A | B|), averaged over query steps.
Gates (docs/SPEC_FP8_INDEXER.md, set before any run): mean recall >= 0.99 and no layer below 0.97.
  indexer_fp8.py report [--ctx 8192 32768 ...] [--json OUT]   run the synthetic study (no GPU, a few seconds)"""
import argparse
import json
import pathlib
import sys

import numpy as np
import ml_dtypes

IDX_DIM, IDX_BLOCK, IDX_HEADS = 128, 4, 4
TOP_CELLS = 2048
TOP_BLOCKS_SOURCE = TOP_CELLS // IDX_BLOCK          # 512 blocks: the engine's budget in cells
TOP_BLOCKS_SPEC_TEXT = 2048                         # the spec text says "top 2,048 blocks"; computed too, see the doc
E4M3_MAX = 448.0
LAYERS = 10
MODES = ("fp32", "row", "g32", "unscaled")
GATE_MEAN, GATE_LAYER = 0.99, 0.97
CLASS = "synthetic"


def e4m3_round(x):
    """float32 -> nearest E4M3FN value (round to nearest even), saturating at +-448, as float32."""
    x = np.clip(np.asarray(x, np.float32), -E4M3_MAX, E4M3_MAX)
    return x.astype(ml_dtypes.float8_e4m3fn).astype(np.float32)


def quantize_rows(k, mode):
    """Key rows [N, 128] float32 -> (dequantized rows float32, stored bytes per row). The dequantized value is what the scoring kernel would see
    after code * scale in a register (FP32)."""
    k = np.asarray(k, np.float32)
    if mode == "fp32":
        return k.copy(), IDX_DIM * 4
    if mode == "unscaled":
        return e4m3_round(k), IDX_DIM
    if mode == "row":
        amax = np.abs(k).max(axis=1, keepdims=True)
        scale = amax / np.float32(E4M3_MAX)
        scale = np.where(scale > 0, scale, np.float32(1.0)).astype(np.float32)  # a denormal amax underflows the scale to 0
        return (e4m3_round(k / scale) * scale).astype(np.float32), IDX_DIM + 4
    if mode == "g32":
        g = k.reshape(k.shape[0], IDX_DIM // 32, 32)
        amax = np.abs(g).max(axis=2, keepdims=True)
        scale = amax / np.float32(E4M3_MAX)
        scale = np.where(scale > 0, scale, np.float32(1.0)).astype(np.float32)  # a denormal amax underflows the scale to 0
        return (e4m3_round(g / scale) * scale).astype(np.float32).reshape(k.shape), IDX_DIM + 4 * (IDX_DIM // 32)
    raise ValueError(f"unknown mode {mode!r}")


def scores(keys, q):
    """logit[b] = sum_h relu(dot(keys[b], q[h])) in float32 with float32 accumulation. keys [N,128], q [4,128] -> [N]."""
    d = np.asarray(keys, np.float32) @ np.asarray(q, np.float32).T
    return np.maximum(d, 0.0).sum(axis=1, dtype=np.float32)


def top_set(logits, k):
    """The block indices of the k largest logits; ties broken by the lower index (deterministic)."""
    k = min(k, len(logits))
    order = np.lexsort((np.arange(len(logits)), -logits))
    return set(order[:k].tolist())


def recall_jaccard(a, b):
    inter = len(a & b)
    return inter / len(a), inter / len(a | b)


def synth_layer(rng, n_blocks, outlier_channels, outlier_gain, n_queries, needles):
    """One layer's synthetic pooled keys and queries. Keys: rms-normed Gaussian rows scaled by a gamma that has `outlier_channels` channels
    boosted by `outlier_gain` (the structure the spec worries about: a per-row scale hides an outlier channel behind the row amax). Queries are
    noisy copies of a few `needles` key rows (a retrieval target) plus noise."""
    gamma = np.ones(IDX_DIM, np.float32)
    idx = rng.choice(IDX_DIM, outlier_channels, replace=False) if outlier_channels else np.array([], int)
    gamma[idx] = outlier_gain
    k = rng.standard_normal((n_blocks, IDX_DIM)).astype(np.float32)
    k = k / np.sqrt((k * k).mean(axis=1, keepdims=True)) * gamma
    qs = []
    for _ in range(n_queries):
        tgt = rng.choice(n_blocks, needles, replace=False)
        q = np.stack([k[rng.choice(tgt)] * 0.5 + rng.standard_normal(IDX_DIM) * 0.5 for _ in range(IDX_HEADS)]).astype(np.float32)
        qs.append(q)
    return k, qs


def evaluate(ctx, mode, seed=11, layers=LAYERS, n_queries=8, top_blocks=TOP_BLOCKS_SOURCE, q_fp8=False, key_scale=1.0):
    """Per-layer mean recall and Jaccard of `mode`'s top-`top_blocks` block set against fp32's, on synthetic data (class `synthetic`)."""
    n_blocks = ctx // IDX_BLOCK
    out = []
    for layer in range(layers):
        rng = np.random.default_rng([seed, layer, ctx])
        oc = (0, 1, 2, 4, 8)[layer % 5]
        gain = (1.0, 6.0, 12.0, 25.0, 50.0)[layer % 5]
        k, qs = synth_layer(rng, n_blocks, oc, gain, n_queries, needles=4)
        k = k * np.float32(key_scale)
        kd, _ = quantize_rows(k, mode)
        rec, jac = [], []
        for q in qs:
            qq = e4m3_round(q) if q_fp8 else q
            a = top_set(scores(k, q), top_blocks)
            b = top_set(scores(kd, qq), top_blocks)
            r, j = recall_jaccard(a, b)
            rec.append(r)
            jac.append(j)
        out.append({"layer": layer, "outlier_channels": oc, "outlier_gain": gain, "recall": float(np.mean(rec)), "jaccard": float(np.mean(jac))})
    return out


def gates(per_layer):
    mean = float(np.mean([p["recall"] for p in per_layer]))
    worst = float(min(p["recall"] for p in per_layer))
    return {"mean_recall": mean, "min_layer_recall": worst, "pass_mean": mean >= GATE_MEAN, "pass_layer": worst >= GATE_LAYER,
            "pass": mean >= GATE_MEAN and worst >= GATE_LAYER}


def bytes_per_block(mode):
    return quantize_rows(np.zeros((1, IDX_DIM), np.float32), mode)[1]


def report(ctxs=(8192, 32768), modes=("row", "g32", "unscaled"), top_blocks=(TOP_BLOCKS_SOURCE, TOP_BLOCKS_SPEC_TEXT), seed=11):
    rows = []
    for ctx in ctxs:
        for tb in top_blocks:
            if tb >= ctx // IDX_BLOCK:
                continue
            for mode in modes:
                for q_fp8 in (False, True):
                    pl = evaluate(ctx, mode, seed=seed, top_blocks=tb, q_fp8=q_fp8)
                    rows.append({"ctx": ctx, "top_blocks": tb, "mode": mode, "q_fp8": q_fp8, "bytes_per_block": bytes_per_block(mode), **gates(pl),
                                 "per_layer_recall": [round(p["recall"], 4) for p in pl]})
    return {"class": CLASS, "note": "synthetic Q/K, not production evidence", "seed": seed, "gate": {"mean": GATE_MEAN, "layer": GATE_LAYER}, "rows": rows}


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=("report",))
    ap.add_argument("--ctx", type=int, nargs="*", default=[8192, 32768])
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    r = report(tuple(a.ctx))
    for x in r["rows"]:
        print(f"ctx {x['ctx']:>6} top{x['top_blocks']:>5} {x['mode']:<9} q_fp8={int(x['q_fp8'])} B/block {x['bytes_per_block']:>3}  mean recall {x['mean_recall']:.4f}  worst layer {x['min_layer_recall']:.4f}  gate {'pass' if x['pass'] else 'FAIL'}")
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(r, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
