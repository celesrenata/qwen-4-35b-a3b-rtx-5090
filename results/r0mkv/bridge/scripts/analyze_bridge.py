#!/usr/bin/env python3
"""FEAT-003 bridge analysis (CPU). Corrected common-saturation accounting (tools/wildfire/gridlock_accounting.py, the module CONVERGENCE used) for every occupied cell,
plus basalt-bench tables. Writes bridge-summary.json and bridge-tables.md.   analyze_bridge.py DIR_WITH_CELLS"""
import json, pathlib, statistics, sys
ROOT = pathlib.Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import gridlock_accounting as ga  # noqa: E402
D = pathlib.Path(sys.argv[1]); out = {"cells": {}, "bench": {}}
for c in sorted(D.iterdir()):
    if not (c / "requests.json").exists() or c.name.startswith("probe"): continue
    reqs = json.loads((c / "requests.json").read_text()); an = ga.analyze_cell(reqs, (c / "server.stdout").read_text())
    lv = {}
    for L, v in (an["patterns"].get("conc") or {}).items():
        cs = v["common_saturation"]; ok = [r for r in reqs if r.get("level") == int(L) and r.get("ok")]
        lv[int(L)] = dict(completed=len(ok), bursts_ok=[sum(1 for b in cs["bursts"] if not b["incomplete"]), len(cs["bursts"])], aggregate_tok_s=cs.get("aggregate_tok_s_median"),
                          per_session_tok_s=cs.get("per_session_tok_s_median"), jain=cs.get("fairness_jain_median"), whole_request_tok_s=((v.get("all") or {}).get("whole_request_wall") or {}).get("tok_s"),
                          prompt_tokens=[min(r["prompt_tokens"] for r in ok), max(r["prompt_tokens"] for r in ok)] if ok else None)
    vr = [l.split(",")[0] for l in (c / "vram-after.txt").read_text().splitlines()] if (c / "vram-after.txt").exists() else []
    out["cells"][c.name] = dict(levels=lv, requests=f"{an['completed']}/{an['requests']}")
for b in sorted((D / "bench").glob("*/bench.json")) if (D / "bench").exists() else []:
    try: out["bench"][b.parent.name] = json.loads(b.read_text())
    except ValueError: out["bench"][b.parent.name] = {"error": "unparsable"}
pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else D / "bridge-summary.json").write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
L = ["| cell | sessions | aggregate tok/s | per-session | Jain | whole-request | bursts ok |", "|---|---:|---:|---:|---:|---:|---|"]
f = lambda x: "n/a" if x is None else f"{x:.1f}"  # noqa: E731
for n, c in out["cells"].items():
    for l, v in sorted(c["levels"].items()):
        L.append(f"| {n} | {l} | {f(v['aggregate_tok_s'])} | {f(v['per_session_tok_s'])} | {f(v['jain'])} | {f(v['whole_request_tok_s'])} | {v['bursts_ok'][0]}/{v['bursts_ok'][1]} |")
print("\n".join(L))
