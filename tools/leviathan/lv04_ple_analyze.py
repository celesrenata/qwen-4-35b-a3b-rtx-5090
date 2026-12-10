#!/usr/bin/env python3
"""LV-04: summarize the PLE job. usage: lv04_ple_analyze.py DIR (= /var/lib/foxfire/leviathan/lv04/ple). Prints a markdown table per cell:
aggregate tok/s per (mode, kind, conc) and the engine's own `ple_trace:` line."""
import json, pathlib, re, sys
D = pathlib.Path(sys.argv[1])
for c in sorted(p for p in D.iterdir() if p.is_dir()):
    f = c / "probe.json"
    if not f.exists(): print(f"## {c.name}: no probe.json"); continue
    r = json.load(open(f)); print(f"## {c.name}  extra={r['extra']!r}")
    for mode, m in r["modes"].items():
        cells = " ".join(f"{x['kind']}/c{x['conc']}={x.get('aggregate_tok_s')}" for x in m["cells"])
        so = c / mode / "server.out"; tr = [l for l in (so.read_text(errors='replace').splitlines() if so.exists() else []) if "ple_trace:" in l]
        print(f"- {mode}: loaded={m['loaded']} acc={m['acc_pct']} tok/window={m['tokens_per_window']}\n  {cells}")
        for l in tr[-1:]: print("  " + l.strip())
    s = c / "stream.txt"
    if s.exists(): print("  stream:", s.read_text().strip())
