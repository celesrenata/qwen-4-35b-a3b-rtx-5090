#!/usr/bin/env python3
"""Labelled supplementary analysis (not a gate verdict): mean dNLL and top-1 disagreement per category, and split by whether the
reference's top-1 equals the forced token (greedy-continuation bias: R0's own greedy continuation favours R0).
  dnll_by_category.py --ref DIR --new DIR --meta META.json --out OUT.json [--boot 10000]"""
import argparse, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import r0mkv_stats as S
from compare_r0mkv import load_streams, category
ap = argparse.ArgumentParser(); ap.add_argument("--ref", required=True); ap.add_argument("--new", required=True); ap.add_argument("--meta")
ap.add_argument("--out", required=True); ap.add_argument("--boot", type=int, default=10000); ap.add_argument("--seed", type=int, default=20261208)
a = ap.parse_args(); meta = json.load(open(a.meta)) if a.meta else None
ref, new = load_streams(a.ref), load_streams(a.new)
per = {s: S.paired_rows(ref[s], new[s]) for s in sorted(set(ref) & set(new))}
out = {}
for c in sorted({category(s, meta) for s in per}):
    st = {s: r for s, r in per.items() if category(s, meta) == c and r}
    row = {}
    for key in ("dnll", "flip"):
        m = S.cluster_bootstrap({s: [float(x[key]) for _, x in r] for s, r in st.items()}, None, n_boot=a.boot, seed=a.seed)
        row[key] = dict(mean=m[0], lo=m[1], hi=m[2])
    for lab, cond in (("forced_is_ref_top1", True), ("forced_not_ref_top1", False)):
        cl = {s: [x["dnll"] for _, x in r if (x["tok"] == x["ref_top1"]) == cond] for s, r in st.items()}
        cl = {s: v for s, v in cl.items() if v}
        if cl:
            m = S.cluster_bootstrap(cl, None, n_boot=a.boot, seed=a.seed); row[lab] = dict(n=sum(len(v) for v in cl.values()), mean=m[0], lo=m[1], hi=m[2])
    row["n"] = sum(len(r) for r in st.values()); out[c] = row
pathlib.Path(a.out).write_text(json.dumps(out, indent=1) + "\n")
for c, r in out.items(): print(c, r["n"], {k: round(v["mean"], 5) if isinstance(v, dict) else v for k, v in r.items() if k != "n"})
