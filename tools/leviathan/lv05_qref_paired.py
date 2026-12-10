#!/usr/bin/env python3
"""LV-05: paired FP32 vs FP8 comparison on the BF16 reference corpus (basalt-bench --quality rows, job lv05_qref34k), same rows both arms.
Each row line of quality_rows.txt is  pos, target id (the BF16 model's own greedy token), target log-prob under the engine, ..., then the engine's
top-K as id:logprob sorted descending.  Per row: top-1 agreement with BF16 (first listed id == target) and the target's log-prob; per conversation
(a position that does not increase starts one) the paired difference FP8 - FP32; conversation-bootstrap 95% interval (2000 resamples, seed 0).
Only rows both engines wrote are compared.  This is a paired difference of two arms under one estimator; it is not a KLD and is not compared with any
other estimator.
  lv05_qref_paired.py FP32_ROWS FP8_ROWS --out FILE    (numpy)"""
import argparse, json, pathlib
import numpy as np

ap = argparse.ArgumentParser(); ap.add_argument("a"); ap.add_argument("b"); ap.add_argument("--out", required=True)
args = ap.parse_args()
convs = []   # per conversation: [n, rows_differ, tlp_a, tlp_b, top1_a, top1_b]
cur = None; last = -1
with open(args.a) as fa, open(args.b) as fb:
    for la, lb in zip(fa, fb):
        pa, pb = la.rstrip("\n").split("\t"), lb.rstrip("\n").split("\t")
        pos = int(pa[0])
        if cur is None or pos <= last:
            cur = [0, 0, 0.0, 0.0, 0, 0]; convs.append(cur)
        last = pos
        assert pa[0] == pb[0] and pa[1] == pb[1], "rows not aligned"
        cur[0] += 1; cur[1] += la != lb
        cur[2] += float(pa[2]); cur[3] += float(pb[2])
        cur[4] += int(pa[4].split(":")[0]) == int(pa[1]); cur[5] += int(pb[4].split(":")[0]) == int(pb[1])
C = np.array(convs, dtype=np.float64)
n = C[:, 0]
rng = np.random.default_rng(0)
idx = rng.integers(0, len(C), size=(2000, len(C)))


def boot(col_b, col_a):   # per-row mean difference b - a over resampled conversations
    S = C[idx]
    d = (S[:, :, col_b].sum(1) - S[:, :, col_a].sum(1)) / S[:, :, 0].sum(1)
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


res = {
    "conversations": len(C), "rows": int(n.sum()), "rows_differing": int(C[:, 1].sum()), "conversations_with_differing_rows": int((C[:, 1] > 0).sum()),
    "mean_target_logprob_fp32": float(C[:, 2].sum() / n.sum()), "mean_target_logprob_fp8": float(C[:, 3].sum() / n.sum()),
    "delta_target_logprob_fp8_minus_fp32": float((C[:, 3].sum() - C[:, 2].sum()) / n.sum()), "delta_target_logprob_ci95": boot(3, 2),
    "top1_pct_fp32": float(100 * C[:, 4].sum() / n.sum()), "top1_pct_fp8": float(100 * C[:, 5].sum() / n.sum()),
    "delta_top1_pct_fp8_minus_fp32": float(100 * (C[:, 5].sum() - C[:, 4].sum()) / n.sum()),
    "delta_top1_pct_ci95": [100 * x for x in boot(5, 4)],
}
dif = C[C[:, 1] > 0]
res["differing_conversations"] = [{"rows": int(r[0]), "rows_differ": int(r[1]), "mean_tlp_fp32": r[2] / r[0], "mean_tlp_fp8": r[3] / r[0],
                                   "top1_fp32": int(r[4]), "top1_fp8": int(r[5])} for r in dif]
pathlib.Path(args.out).write_text(json.dumps(res, indent=1))
print(json.dumps({k: res[k] for k in res if k != "differing_conversations"}, indent=1))
for d in res["differing_conversations"]:
    print(d)
