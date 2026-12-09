#!/usr/bin/env python3
"""ASCEND-03 table from the three spec_conc_probe outputs (fetched to results/ascend/a03/). Prints markdown; writes results/ascend/a03_summary.json."""
import json, pathlib, statistics
ROOT = pathlib.Path(__file__).resolve().parents[2]
D = ROOT / "results/ascend/a03"
ENG = {"int": "INTEGRATED", "pidf2solo": "PI-DF2 solo (#1850)", "pidf2bat": "PI-DF2 batched (#1843)"}
def q(xs, p): xs = sorted(xs); return xs[min(len(xs) - 1, int(p * (len(xs) - 1) + 0.5))]
out = {}
for e in ENG:
    f = D / f"conc-{e}" / "probe.json"
    if not f.exists(): continue
    r = json.loads(f.read_text())
    for mode, m in r["modes"].items():
        for c in m["cells"]:
            if c["kind"] != "conc": continue
            L = c["latencies_s"]
            out.setdefault(e, {}).setdefault(mode, {})[c["conc"]] = {"agg_tok_s": c["aggregate_tok_s"], "tok_per_wall_ms": c["committed_tokens_per_wall_ms"], "lat_p50": q(L, .5), "lat_p90": q(L, .9), "lat_p99": q(L, .99), "lat_max": max(L)}
(ROOT / "results/ascend/a03_summary.json").write_text(json.dumps(out, indent=1) + "\n")
print("| engine | mode | conc | agg tok/s (committed tokens per wall ms) | latency p50 / p90 / p99 / max s |"); print("|---|---|---|---|---|")
for e, modes in out.items():
    for mode, cs in modes.items():
        for c, v in sorted(cs.items()):
            print(f"| {ENG[e]} | {mode} | {c} | {v['agg_tok_s']} ({v['tok_per_wall_ms']}) | {v['lat_p50']:.2f} / {v['lat_p90']:.2f} / {v['lat_p99']:.2f} / {v['lat_max']:.2f} |")
