#!/usr/bin/env python3
"""Labelled supplementary dNLL analysis (the frozen verdict stays on the mean): per category and overall, mean (clustered CI),
median, 1%/5% symmetric trimmed means, and the share of the summed dNLL carried by the top 1%/5% |dNLL| positions.
  dnll_tail.py --run NAME=REFDIR:NEWDIR ... --meta META.json --out OUT.json [--boot 10000]"""
import argparse, json, pathlib, statistics, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import r0mkv_stats as S
from compare_r0mkv import load_streams, category
ap = argparse.ArgumentParser(); ap.add_argument("--run", action="append", required=True); ap.add_argument("--meta"); ap.add_argument("--out", required=True)
ap.add_argument("--boot", type=int, default=10000); ap.add_argument("--seed", type=int, default=20261208)
a = ap.parse_args(); meta = json.load(open(a.meta)) if a.meta else None
def trimmed(v, f):
    v = sorted(v); k = int(len(v) * f); return statistics.fmean(v[k:len(v) - k]) if len(v) > 2 * k else None
def summary(cl):
    v = [x for xs in cl.values() for x in xs]; m = S.cluster_bootstrap(cl, None, n_boot=a.boot, seed=a.seed)
    tot = sum(v); srt = sorted(v, key=abs, reverse=True)
    share = lambda f: (sum(srt[:max(1, int(len(v) * f))]) / tot) if tot else None
    return dict(n=len(v), mean=m[0], lo=m[1], hi=m[2], median=statistics.median(v), trim1=trimmed(v, 0.01), trim5=trimmed(v, 0.05),
                share_top1pct_abs=share(0.01), share_top5pct_abs=share(0.05), frac_positive=sum(x > 0 for x in v) / len(v))
out = {}
allcl = {}
for r in a.run:
    name, dirs = r.split("=", 1); rd, nd = dirs.split(":")
    ref, new = load_streams(rd), load_streams(nd)
    for s in sorted(set(ref) & set(new)):
        allcl[f"{name}/{s}"] = (category(s, meta), [m["dnll"] for _, m in S.paired_rows(ref[s], new[s])])
cats = sorted({c for c, _ in allcl.values()})
out["all"] = summary({k: v for k, (c, v) in allcl.items() if v})
out["corpus_only"] = summary({k: v for k, (c, v) in allcl.items() if v and c in ("toolcall", "codeedit", "needle")})
for c in cats: out[c] = summary({k: v for k, (cc, v) in allcl.items() if v and cc == c})
pathlib.Path(a.out).write_text(json.dumps(out, indent=1) + "\n")
for k, r in out.items(): print(f"{k:12s} n={r['n']:6d} mean={r['mean']:.5f} [{r['lo']:.5f},{r['hi']:.5f}] median={r['median']:.5f} trim1={r['trim1']:.5f} trim5={r['trim5']:.5f} top1%share={r['share_top1pct_abs']:.2f} top5%share={r['share_top5pct_abs']:.2f} pos={r['frac_positive']:.3f}")
