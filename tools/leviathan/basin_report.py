#!/usr/bin/env python3
"""Markdown capacity table from LV-01D result.json files: basin_report.py DIR [DIR...] where each DIR is a job output directory
(/var/lib/foxfire/leviathan/lv01/d/<name>-<jobid>, copied locally) holding a1/ a2/ ... result.json. One row per attempt; the job id is the
directory suffix. Fields are the measured ones recorded by basin_capacity.py; nothing is inferred from names."""
import json, sys, glob, pathlib
rows = []
for d in sys.argv[1:]:
    d = pathlib.Path(d)
    for f in sorted(d.glob("a*/result.json")):
        r = json.load(open(f)); a = r["args"]; t = r.get("telemetry") or {}; h = t.get("host") or {}; c = r.get("counters") or {}; b = r.get("boot") or {}; pre = r["preflight"]
        pw = (t.get("pcie_overlap_window") or t.get("pcie_all") or {}).get("rx_MBps") or {}
        rows.append((d.name, f.parent.name, r["status"], f"{a['sessions']}x{a['ctx']}", a["spec"], a["indexer"], a["kv_resident"] or "resident",
            "yes" if r.get("exact") == [True] * a["sessions"] else (f"{sum(r.get('exact') or [])}/{a['sessions']}" if r.get("exact") else "-"),
            f"{r.get('max_sessions_decoding_at_once','-')}/{a['sessions']}", r.get("min_expert_slots", "-"),
            f"{t.get('peak_mib','-')}", f"{pre.get('host_pinned_kv_gib')}", f"{h.get('peak_rss_gib','-')}/{h.get('min_mem_available_gib','-')}",
            f"{pw.get('mean','-')}/{pw.get('max','-')}", f"{c.get('hit_pct','-')}", f"{round(c['h2d_bytes']/2**20,1) if c.get('h2d_bytes') else '-'}", f"{c.get('blocks_per_round','-')}",
            f"{r.get('decode_tokps_overlap_total','-')}", f"{r.get('overlap_window_s','-')}"))
print("| job dir | att | status | config | spec | idx | hot cells | exact | decoding at once | min experts | peak VRAM MiB | host pinned K/V GiB | host RSS peak / MemAvail min GiB | PCIe rx MB/s mean/max | hit % | H2D MiB | blocks/round | decode tok/s (overlap) | overlap s |")
print("|" + "---|" * 19)
for r in rows: print("| " + " | ".join(str(x) for x in r) + " |")
