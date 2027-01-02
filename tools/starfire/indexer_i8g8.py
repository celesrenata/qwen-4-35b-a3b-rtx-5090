#!/usr/bin/env python3
"""STARFIRE B01: INT8-group16 pooled indexer keys (`i8g8`), CPU reference and the same retrieval screen as tools/wildfire/indexer_fp8.py.

Byte accounting is deliberately split into two numbers. `bytes_per_cell()` is the payload-only cost of the stored INT8 key rows over the
10 QSA layers: 10 * 160 / 4 = 400 B/cell. `bytes_per_cell_total()` adds CR-03's table metadata overhead: 10 * 160 / 4 + 10 = 410 B/cell.
Tests and manifests record both so the 400 B payload figure cannot be mistaken for CR-03's 410 B total figure.

EVIDENCE CLASS: SYNTHETIC. The Q/K generated here are not Qwen4 activations. The numbers show that the arithmetic, the byte counts and the
screen's ranking work; they are not a production quality claim and must not be cited as one. No number in this file has been measured on a GPU.

Why this variant exists (the candidate B01 screen):
  The engine's pooled indexer key row is 128 values per block of 4 cells, stored per QSA layer. Three representations are already screened
  (docs/crown/CR03_INDEXER.md, tools/wildfire/indexer_fp8.py): FP32 (512 B/row, the default), E4M3 with one scale per row (`e4m3r`, 132 B) or four
  per row (`e4m3g4`, 144 B), and INT8 with one scale per row (`i8r`, 132 B) or four per row (`i8g4`, 144 B). The screening decision recorded in
  docs/crown/CR03_INDEXER.md kept FP32 as the default; CR03 never carried an INT8 code with sixteen values per group, which is the next step down
  from `i8g4` (eight FP32 scales per 128-value row, 136 B) and the same group size as the NVFP4 block (`tools/quantize/nvfp4_ref.py`, BLOCK = 16).
  This file answers only the question a CPU can answer: what does an INT8 code with 16 values per group cost, how accurate is its arithmetic, and
  where does it rank against the variants already screened on synthetic outlier structure. Selection exactness on real activations is a GPU
  question and is NOT answered here (see results/starfire/manifests/starfire-patches.sha256.json, `blocked_pending_gpu_authorization`).

Arithmetic (the engine's own rule, docs/crown/CR03_INDEXER.md "Design"):
  scale = amax(group) / 127, computed in float32; a group whose scale would be denormal or zero stores scale 0 and codes 0;
  code  = round-half-away-from-zero (the kernel's `rn`) of y / scale, clamped to [-127, 127];
  decode = float32(code) * scale, one multiply, then the unchanged FP32 dot products in the unchanged order.
  The row is self-contained: [128 int8 codes][8 float32 scales] = 160 B, so a row can never pair with another row's scale.
  INT8's step is coarser than E4M3's at the same group amax (amax/127 rather than amax/448), so its half-step is 3.5x the E4M3 one inside a
  group; group16 buys the outlier isolation that group32 and group128 do not, at 16 B a row more than `i8g4`. Both bounds are asserted in
  tests/starfire/test_starfire_b01_i8g8.py rather than argued here.
"""
from __future__ import annotations

import sys

import numpy as np

_TOOLS = __import__("pathlib").Path(__file__).resolve().parents[1]
for _p in (str(_TOOLS), str(_TOOLS / "wildfire")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import indexer_fp8 as ix  # noqa: E402  (the FP32/E4M3 reference, the score formula, the gates: reused, not re-derived)

IDX_DIM = ix.IDX_DIM                 # 128 values per pooled key row
GROUP = 16                           # values per scale group: the candidate's group size (NVFP4's block, tools/quantize/nvfp4_ref.py BLOCK)
GROUPS = IDX_DIM // GROUP            # 8 scales per row
CODE_MAX = 127.0                     # INT8 code range (the engine's INT8 rule), not E4M3's 448
SCALE_BYTES = 4                      # the scales are float32, as in every CR03 representation
CODE_BYTES = IDX_DIM                 # one int8 code per value
ROW_BYTES = CODE_BYTES + GROUPS * SCALE_BYTES           # 128 + 8 * 4 = 160 B
MODE = "i8g8"                        # the value the toggle takes
LAYERS = ix.LAYERS                   # 10 QSA layers
IDX_BLOCK = ix.IDX_BLOCK             # 4 cells per pooled row
CLASS = "synthetic"
E4M3_MAX = ix.E4M3_MAX               # 448, for the bound comparison in the docstring above
# CR03's gate was declared before any of its runs and is reused here unchanged, threshold and provenance together
GATE_SOURCE = "docs/crown/CR03_INDEXER.md (set before any run)"


def int8_round(x):
    """float32 -> nearest int in [-127, 127], ties away from zero (the kernel's `rn` clamped), as float32.

    `np.rint` is round-half-to-EVEN, which is not the engine's rule; a tie is a value exactly half a step above an integer code, so it is
    handled by hand and the difference from `rint` is asserted by the tests rather than hidden here.
    """
    x = np.asarray(x, np.float32)
    r = np.rint(x)
    # away from zero at exact ties: rint rounds 2.5 -> 2 and -2.5 -> -2; the engine rounds both outward
    tie = (np.abs(x - r) == 0.5) & (np.trunc(r) != x)
    r = np.where(tie, np.sign(x) * (np.floor(np.abs(x)) + 1.0), r)
    return np.clip(r, -CODE_MAX, CODE_MAX).astype(np.float32)


def quantize_rows(k, mode=MODE):
    """Key rows [N, 128] float32 -> (dequantized rows float32, stored bytes per row), the same contract as indexer_fp8.quantize_rows.

    The dequantized value is what the scoring kernel sees after `float(code) * scale` in a register (float32).
    This module implements only `i8g8`; every other mode is delegated to the existing reference so the screen can rank them on the
    same rows without re-deriving them.
    """
    if mode != MODE:
        return ix.quantize_rows(k, mode)
    k = np.asarray(k, np.float32)
    g = k.reshape(k.shape[0], GROUPS, GROUP)
    amax = np.abs(g).max(axis=2, keepdims=True)
    scale = amax / np.float32(CODE_MAX)
    # a zero group, or one whose scale would be denormal in float32, stores scale 0 and codes 0 (the engine's rule; a denormal scale
    # would make the decode of the whole group wrong by a factor the reader cannot recover)
    scale = np.where((amax > 0) & (scale > np.float32(2.0 ** -126)), scale, np.float32(0.0)).astype(np.float32)
    q = int8_round(np.divide(g, scale, out=np.zeros_like(g), where=scale > 0))
    codes = np.clip(q, -CODE_MAX, CODE_MAX).astype(np.int8)
    dec = (codes.astype(np.float32) * np.broadcast_to(scale, g.shape)).astype(np.float32).reshape(k.shape)
    return dec, ROW_BYTES


def codes_and_scales(k):
    """(int8 codes [N, 128], float32 scales [N, 8]) of the same rows, for the byte-layout and round-trip checks."""
    k = np.asarray(k, np.float32)
    g = k.reshape(k.shape[0], GROUPS, GROUP)
    amax = np.abs(g).max(axis=2, keepdims=True)
    scale = amax / np.float32(CODE_MAX)
    scale = np.where((amax > 0) & (scale > np.float32(2.0 ** -126)), scale, np.float32(0.0)).astype(np.float32)
    q = np.clip(int8_round(np.divide(g, scale, out=np.zeros_like(g), where=scale > 0)), -CODE_MAX, CODE_MAX)
    return q.astype(np.int8).reshape(k.shape), scale.reshape(k.shape[0], GROUPS)


def bytes_per_block(mode=MODE):
    return quantize_rows(np.zeros((1, IDX_DIM), np.float32), mode)[1]


def bytes_per_cell():
    """Payload-only B per context cell over the 10 QSA layers: 10 * row_bytes / IDX_BLOCK = 400 B/cell.

    This excludes the +10 B/cell metadata overhead shown in docs/crown/CR03_INDEXER.md's table formula. Use
    bytes_per_cell_total() when reconciling with that table's total-cost column.
    """
    return LAYERS * ROW_BYTES / IDX_BLOCK


def bytes_per_cell_total():
    """Total B per context cell over the 10 QSA layers from CR-03's table: payload + 10 B/cell metadata overhead = 410 B/cell."""
    return LAYERS * ROW_BYTES / IDX_BLOCK + 10.0


def error_bound(row):
    """Half a step of the group amax for a row: 0.5 * (amax_group / 127) per element, the bound CR03 uses for the scaled rows."""
    row = np.asarray(row, np.float32).reshape(GROUPS, GROUP)
    return float((np.abs(row).max(axis=1) / np.float32(CODE_MAX)).max()) * 0.5


def screen(ctx=8192, seed=11, layers=LAYERS, n_queries=8, top_blocks=ix.TOP_BLOCKS_SOURCE, modes=("row", "g32", "i8g8", "unscaled")):
    """Recall/Jaccard of each mode's top-block set against the FP32 top set, on the same synthetic layers as indexer_fp8.evaluate.

    The synthetic layers, the seed, the gate thresholds and the tie-break are indexer_fp8's; only the extra mode is added here.
    """
    out = []
    for layer in range(layers):
        rng = np.random.default_rng([seed, layer, ctx])
        oc = (0, 1, 2, 4, 8)[layer % 5]
        gain = (1.0, 6.0, 12.0, 25.0, 50.0)[layer % 5]
        k, qs = ix.synth_layer(rng, ctx // IDX_BLOCK, oc, gain, n_queries, needles=4)
        per_mode = {}
        for mode in modes:
            kd = k.copy() if mode == "fp32" else quantize_rows(k, mode)[0]
            rec, jac = [], []
            for q in qs:
                a = ix.top_set(ix.scores(k, q), top_blocks)
                b = ix.top_set(ix.scores(kd, q), top_blocks)
                r, j = ix.recall_jaccard(a, b)
                rec.append(r)
                jac.append(j)
            per_mode[mode] = {"recall": float(np.mean(rec)), "jaccard": float(np.mean(jac))}
        out.append({"layer": layer, "outlier_channels": oc, "outlier_gain": gain, **per_mode})
    return out


def gates(per_layer, mode):
    """CR03's gate (mean recall >= 0.99, no layer below 0.97) applied to one mode's column of a screen() result."""
    rec = [p[mode]["recall"] for p in per_layer]
    mean = float(np.mean(rec))
    worst = float(min(rec))
    g = ix.gates([{"recall": r} for r in rec])
    g["mean_recall"], g["min_layer_recall"], g["mode"] = mean, worst, mode
    # the threshold and where it came from travel with the result, so a recorded row is self-describing
    g["gate"] = {"mean": ix.GATE_MEAN, "layer": ix.GATE_LAYER, "source": GATE_SOURCE}
    return g


def report(ctx=8192, seed=11, modes=("row", "g32", "i8g8", "unscaled"), layers=LAYERS, n_queries=8):
    """The screen as JSON-shaped data, so a caller can record it. The numbers are class `synthetic`."""
    per = screen(ctx=ctx, seed=seed, modes=modes, layers=layers, n_queries=n_queries)
    return {
        "class": CLASS,
        "note": "synthetic Q/K on the same layers as tools/wildfire/indexer_fp8.py; not production evidence, not a GPU result",
        "ctx": ctx,
        "seed": seed,
        "layers": layers,
        "n_queries": n_queries,
        "gate": {"mean": ix.GATE_MEAN, "layer": ix.GATE_LAYER, "source": GATE_SOURCE},
        "row_bytes": {m: quantize_rows(np.zeros((1, IDX_DIM), np.float32), m)[1] for m in modes},
        "rows": [{"mode": m, **gates(per, m)} for m in modes],
        "per_layer": per,
    }


if __name__ == "__main__":
    import argparse
    import json
    import pathlib

    ap = argparse.ArgumentParser(description="STARFIRE B01 candidate screen (synthetic)")
    ap.add_argument("cmd", choices=("report",), nargs="?", default="report")
    ap.add_argument("--ctx", type=int, default=8192)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--layers", type=int, default=LAYERS)
    ap.add_argument("--n-queries", type=int, default=8)
    ap.add_argument("--json")
    a = ap.parse_args()
    r = report(ctx=a.ctx, seed=a.seed, layers=a.layers, n_queries=a.n_queries)
    print(f"class {r['class']}: {r['note']}")
    print(f"{MODE} = {CODE_BYTES} int8 codes + {GROUPS} float32 scales = {ROW_BYTES} B per row; "
          f"{bytes_per_cell():.0f} B/cell payload over {LAYERS} layers, {bytes_per_cell_total():.0f} B/cell total with +10 B metadata "
          f"(fp32 payload today is {ix.bytes_per_block('fp32') * LAYERS / IDX_BLOCK:.0f}, e4m3g4 payload is "
          f"{ix.bytes_per_block('g32') * LAYERS / IDX_BLOCK:.0f}).")
    for x in r["rows"]:
        print(f"  {x['mode']:<8} B/row {r['row_bytes'][x['mode']]:>3}  mean recall {x['mean_recall']:.4f}  "
              f"worst layer {x['min_layer_recall']:.4f}  gate {'pass' if x['pass'] else 'FAIL'}")
    print("The gate is CR03's real-activation gate reused unchanged on synthetic keys. A FAIL here is a property of the synthetic "
          "structure (an unscaled E4M3 row loses its small-magnitude keys, tests/wildfire/test_indexer_fp8.py) and is not a defect of "
          "the candidate. Nothing in this run is a production result and nothing here was measured on a GPU.")
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(r, indent=1) + "\n")
