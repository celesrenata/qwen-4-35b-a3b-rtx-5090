#!/usr/bin/env python3
"""Attribute R0M-KV's error to the representation factors (one-factor-at-a-time variants from R0). CPU only.
  attribution_r0mkv.py --ref DIR_R0 --full DIR_R0MKV --variant V1=DIR --variant V2=DIR ... --out OUT.json [--md OUT.md]
Each DIR holds tf_<stream>.tsv scored on the same streams. Per variant: mean KLD, mean dNLL, top-1 disagreement against R0 with
clustered paired bootstrap CIs (same procedure and seed as the gate). Non-additive residual per position:
  dNLL: dNLL(R0M-KV) - sum_i dNLL(V_i);  KLD: KLD(R0M-KV) - sum_i KLD(V_i)   (positions present in every run)."""
import argparse, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import r0mkv_stats as S
from compare_r0mkv import load_streams
FACTORS = {"V1": "dense_i8 (int8 dense weights + int8 activations)", "V2": "hc_fp8 (E4M3 HC up-projection/mix, changed activation execution)",
           "V3": "head_i8 (int8 lm_head)", "V4": "IQ4_NL PLE"}
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", required=True); ap.add_argument("--full", required=True); ap.add_argument("--variant", action="append", default=[])
    ap.add_argument("--out", required=True); ap.add_argument("--md"); ap.add_argument("--boot", type=int, default=10000); ap.add_argument("--seed", type=int, default=20261208)
    a = ap.parse_args()
    ref = load_streams(a.ref); runs = {"full": load_streams(a.full)}
    for v in a.variant:
        k, d = v.split("=", 1); runs[k] = load_streams(d)
    streams = sorted(set(ref).intersection(*[set(r) for r in runs.values()]))
    pm = {k: {s: {p: m for p, m in S.paired_rows(ref[s], r[s])} for s in streams} for k, r in runs.items()}
    common = {s: sorted(set.intersection(*[set(pm[k][s]) for k in pm])) for s in streams}
    def cl(fn): return {s: [fn(s, p) for p in common[s]] for s in streams if common[s]}
    def ci(c): return S.cluster_bootstrap(c, None, n_boot=a.boot, seed=a.seed)
    out = {"n_positions": sum(len(v) for v in common.values()), "n_streams": len(streams), "seed": a.seed, "n_boot": a.boot, "runs": {}}
    for k in pm:
        row = {}
        for key in ("kld", "dnll", "flip"):
            m = ci(cl(lambda s, p, k=k, key=key: float(pm[k][s][p][key]))); row[key] = dict(mean=m[0], lo=m[1], hi=m[2])
        row["factor"] = "R0M-KV (all factors)" if k == "full" else FACTORS.get(k, k)
        out["runs"][k] = row
    vs = [k for k in pm if k != "full"]
    if vs:
        for key in ("dnll", "kld"):
            m = ci(cl(lambda s, p, key=key: pm["full"][s][p][key] - sum(pm[k][s][p][key] for k in vs)))
            tot = out["runs"]["full"][key]["mean"]; ssum = sum(out["runs"][k][key]["mean"] for k in vs)
            out[f"residual_{key}"] = dict(full=tot, sum_of_single=ssum, residual=m[0], lo=m[1], hi=m[2],
                                          excludes_zero=bool(m[1] > 0 or m[2] < 0), share_of_total_explained=(ssum / tot if tot else None))
    pathlib.Path(a.out).write_text(json.dumps(out, indent=1) + "\n")
    L = ["| run | factor | KLD (CI) | dNLL (CI) | top-1 disagree (CI) |", "|---|---|---|---|---|"]
    for k, r in out["runs"].items():
        f = lambda x, n=5: f"{x['mean']:.{n}f} [{x['lo']:.{n}f}, {x['hi']:.{n}f}]"
        L.append(f"| {k} | {r['factor']} | {f(r['kld'])} | {f(r['dnll'])} | {f(r['flip'], 4)} |")
    for key in ("residual_dnll", "residual_kld"):
        if key in out: r = out[key]; L.append(f"\n{key}: full {r['full']:.5f}, sum of single factors {r['sum_of_single']:.5f}, non-additive residual {r['residual']:.5f} [{r['lo']:.5f}, {r['hi']:.5f}]" + (" (interaction: CI excludes 0)" if r["excludes_zero"] else " (CI contains 0)"))
    md = "\n".join(L) + "\n"
    if a.md: pathlib.Path(a.md).write_text(md)
    print(md)
if __name__ == "__main__": main()
