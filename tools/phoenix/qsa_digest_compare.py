#!/usr/bin/env python3
"""PHOENIX C2: compare two arms' BASALT_QSA_SCORE_DIGEST files (H-tie, QSA_PARTITION_ANALYSIS.md amendment 2).
  qsa_digest_compare.py A/digest.txt B/digest.txt [--from POS]
Lines: layer pos nbid t0 stride active score_hash sel_hash kth ties zeros nsel. The last line per (layer, pos) is the row's final
record (warm-up reads come first; positions of the fixture prompt are read last). Prints, in position order, the first rows whose
selected sets differ, with both arms' score hashes, cutoff ties and zeros; and counts over all common rows."""
import sys, json
def load(p):
    d = {}
    for l in open(p):
        f = l.split()
        if len(f) != 12: continue
        layer, pos = int(f[0]), int(f[1])
        d[(layer, pos)] = {"nbid": int(f[2]), "t0": int(f[3]), "stride": int(f[4]), "active": int(f[5]), "sh": f[6], "ih": f[7],
                           "kth": float(f[8]), "ties": int(f[9]), "zeros": int(f[10]), "nsel": int(f[11])}
    return d
a, b = load(sys.argv[1]), load(sys.argv[2])
lo = int(sys.argv[sys.argv.index("--from") + 1]) if "--from" in sys.argv else 0
common = sorted(k for k in set(a) & set(b) if k[1] >= lo)
sel_diff = [k for k in common if a[k]["ih"] != b[k]["ih"]]
score_diff = [k for k in common if a[k]["sh"] != b[k]["sh"]]
both = [k for k in sel_diff if a[k]["sh"] == b[k]["sh"]]
first = sorted(sel_diff, key=lambda k: (k[1], k[0]))[:12]
fs = sorted(score_diff, key=lambda k: (k[1], k[0]))[:5]
out = {"common_rows": len(common), "selection_differs": len(sel_diff), "scores_differ": len(score_diff),
       "selection_differs_with_equal_scores": len(both),
       "first_selection_diffs": [{"layer": k[0], "pos": k[1], "A": a[k], "B": b[k]} for k in first],
       "first_score_diffs": [{"layer": k[0], "pos": k[1], "A": a[k], "B": b[k]} for k in fs],
       "ties_at_cutoff_over_1_fraction_A": round(sum(1 for k in common if a[k]["ties"] > 1) / max(1, len(common)), 4)}
print(json.dumps(out, indent=1))
