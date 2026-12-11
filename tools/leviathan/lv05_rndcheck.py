#!/usr/bin/env python3
"""LV-05: is the rounding-only engine (lv05dbgrnd: FP32 pooled rows holding E4M3-rounded values) the FP8 engine's indexer, bit for bit?
For each task of a trace tree pair, compares the block-score traces (QSC1) and selection traces (QTR1) of  A = TREE/dbg18/fp8  (real FP8 storage)
against B = TREE/rnd18/rnd  (FP32 storage, rounded values), window by window, layer by layer, row by row: the scores must be equal float for
float and the selections identical.  FP32 (TREE/dbg18/fp32) against A is reported for contrast.   lv05_rndcheck.py TREE --out FILE   (numpy)"""
import argparse, json, pathlib, sys
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from lv05_selmatch import read_scores, read_sel

ap = argparse.ArgumentParser(); ap.add_argument("tree"); ap.add_argument("--out", required=True); ap.add_argument("--rep", type=int, default=0)
a = ap.parse_args(); T = pathlib.Path(a.tree)
res = {"tasks": {}}
tot = {"windows": 0, "layer_rows": 0, "score_arrays_equal": 0, "selection_equal": 0, "max_abs_score_diff": 0.0, "fp32_vs_fp8_score_arrays_equal": 0, "fp32_vs_fp8_selection_equal": 0}


def cmp(da, db):
    SA, SB = list(read_scores(da / "score.trace")), list(read_scores(db / "score.trace"))
    TA, TB = list(read_sel(da / "qsa.trace")), list(read_sel(db / "qsa.trace"))
    n = min(len(SA), len(SB)); r = {"windows_a": len(SA), "windows_b": len(SB), "windows": n, "layer_rows": 0, "scores_eq": 0, "sel_eq": 0, "max_abs": 0.0}
    for i in range(n):
        _, rows, _, LA = SA[i]; _, rows_b, _, LB = SB[i]
        if rows != rows_b:
            continue
        for l, (step, sa) in LA.items():
            if l not in LB:
                continue
            for k in range(rows):
                x, y = sa[k], LB[l][1][k]
                m = min(len(x), len(y))
                r["layer_rows"] += 1
                if len(x) == len(y) and np.array_equal(x, y, equal_nan=True):
                    r["scores_eq"] += 1
                else:
                    f = np.isfinite(x[:m]) & np.isfinite(y[:m])
                    r["max_abs"] = max(r["max_abs"], float(np.max(np.abs(x[:m][f] - y[:m][f]))) if f.any() else 0.0)
                if i < len(TA) and i < len(TB) and l in TA[i][3] and l in TB[i][3]:
                    r["sel_eq"] += int(set((TA[i][3][l][k][TA[i][3][l][k] >= 0] // 4).tolist()) == set((TB[i][3][l][k][TB[i][3][l][k] >= 0] // 4).tolist()))
    return r


for td in sorted((T / "rnd18/rnd").iterdir()):
    t = td.name
    A = T / "dbg18/fp8" / t / f"rep{a.rep}"; B = td / f"rep{a.rep}"; C = T / "dbg18/fp32" / t / f"rep{a.rep}"
    x = cmp(A, B); y = cmp(C, A)
    res["tasks"][t] = {"rounding_only_vs_fp8": x, "fp32_vs_fp8": y}
    tot["windows"] += x["windows"]; tot["layer_rows"] += x["layer_rows"]; tot["score_arrays_equal"] += x["scores_eq"]; tot["selection_equal"] += x["sel_eq"]
    tot["max_abs_score_diff"] = max(tot["max_abs_score_diff"], x["max_abs"])
    tot["fp32_vs_fp8_score_arrays_equal"] += y["scores_eq"]; tot["fp32_vs_fp8_selection_equal"] += y["sel_eq"]
res["total"] = tot
pathlib.Path(a.out).write_text(json.dumps(res, indent=1))
print(json.dumps(tot))
