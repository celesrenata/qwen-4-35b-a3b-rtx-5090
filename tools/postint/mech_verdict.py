#!/usr/bin/env python3
"""POSTINT #1980 decision: do exact-row graph capture, graph eviction, per-round host synchronization or the host-mediated draft-to-verify handoff matter for the six-agent workload?
  mech_verdict.py --events EVENTS.jsonl [--engine-log engine.log] [--critical-path CP.json] [--json OUT]        (CPU only; no engine, no GPU)
EVENTS: BASALT_QWEN4_SCHED_EVENTS with categories iter,rows,graph,sync,kpath (host side, non-perturbing) from the integrated speculative six-agent cell (the nsys cell collects them
on the same clock). CP.json: tools/wildfire/gridlock_critical_path.py output for that cell's nsys sqlite. Thresholds are fixed here, before any run (homelab judgement; the
critical-path ones are gridlock_critical_path.CP_THRESHOLDS, unchanged).
  M1 exact-row capture   MATERIAL if capture windows >= 1 % of windows, or the graph_capture sync time >= 1 % of window wall, or the captured graphs' kpath graph_mib sum >= 1024
  M2 graph eviction      MATERIAL if the engine log has at least one "given up for" line (the device-full eviction message); needs --engine-log, else UNKNOWN
  M3 per-round host sync  needs CP.json: CANDIDATE if extension_upper_share >= 0.05 or blocked_share >= 0.02, else NOT_MATERIAL; UNKNOWN without it
  M4 draft->verify handoff  ceiling from events alone: between_window_share = idle between consecutive windows (gaps under 50 ms) / (gaps + window time). It also contains the draft
      pass's GPU work and the commit, so it is an upper bound on what a device-resident handoff or a draft graph can recover.
      NOT_MATERIAL below 0.05; CANDIDATE (read M3's classes and the PI-DF2 A/B) from 0.05 to 0.15; MATERIAL_LIKELY at 0.15 or more.
A speculation-off cell (--spec 0) has one row count (R = sessions): M1/M2 are trivially quiet and M4 has no draft, so such a cell cannot decide M4; the verdict says so."""
from __future__ import annotations
import argparse
import json
import pathlib
import re
import sys

GAP_MAX_NS = 50_000_000
EVICT_RE = re.compile(r"given up for")


def verdict(events: list[dict], engine_log: str | None = None, cp: dict | None = None) -> dict:
    ws = sorted((r for r in events if r.get("ev") == "iter"), key=lambda r: r["t_ns"])
    kp = [r for r in events if r.get("ev") == "kpath"]
    out: dict = {"windows": len(ws)}
    if not ws:
        return dict(out, note="no iter records")
    wall = sum(w["t_end_ns"] - w["t_ns"] for w in ws)
    caps = sum(1 for w in ws if w.get("graph_mode") == "capture")
    cap_ns = sum(y["ns"] for w in ws for y in w.get("sync", []) if y.get("reason") == "graph_capture")
    graph_mib = round(sum(k.get("graph_mib", 0.0) for k in kp), 1)
    rows = sorted({w.get("packed_rows") for w in ws if w.get("packed_rows") is not None})
    m1 = {"distinct_row_counts": len(rows), "capture_windows": caps, "capture_frac": round(caps / len(ws), 4), "graph_capture_sync_share": round(cap_ns / wall, 4) if wall else None,
          "kpath_graph_mib": graph_mib}
    m1["verdict"] = "MATERIAL" if (m1["capture_frac"] >= 0.01 or (m1["graph_capture_sync_share"] or 0) >= 0.01 or graph_mib >= 1024) else "NOT_MATERIAL"
    n_ev = len(EVICT_RE.findall(engine_log)) if engine_log is not None else None
    m2 = {"eviction_lines": n_ev, "verdict": "UNKNOWN" if n_ev is None else ("MATERIAL" if n_ev else "NOT_MATERIAL")}
    gaps = [b["t_ns"] - a["t_end_ns"] for a, b in zip(ws, ws[1:]) if 0 <= b["t_ns"] - a["t_end_ns"] < GAP_MAX_NS]
    gsum = sum(gaps)
    share = round(gsum / (gsum + wall), 4) if wall else None
    m4 = {"between_window_share": share, "gaps_counted": len(gaps), "mean_gap_us": round(gsum / len(gaps) / 1000, 1) if gaps else None,
          "mean_window_us": round(wall / len(ws) / 1000, 1), "max_row_count": rows[-1] if rows else None, "multi_row_windows": sum(1 for w in ws if (w.get("packed_rows") or 0) > len(w.get("serviced", [])))}
    m4["verdict"] = ("NO_SPECULATION_IN_CELL" if m4["multi_row_windows"] == 0 else "NOT_MATERIAL" if (share or 0) < 0.05 else "CANDIDATE" if (share or 0) < 0.15 else "MATERIAL_LIKELY")
    if cp:
        c = cp.get("classes", {})
        ext = (c.get("extension_upper") or {}).get("share")
        blk = (c.get("blocked") or {}).get("share")
        m3 = {"extension_upper_share": ext, "blocked_share": blk, "label": (cp.get("label") or {}).get("label") if isinstance(cp.get("label"), dict) else cp.get("label")}
        m3["verdict"] = "CANDIDATE" if ((ext or 0) >= 0.05 or (blk or 0) >= 0.02) else "NOT_MATERIAL"
    else:
        m3 = {"verdict": "UNKNOWN", "note": "needs the nsys critical-path JSON"}
    return dict(out, M1_exact_row_capture=m1, M2_graph_eviction=m2, M3_host_sync=m3, M4_handoff=m4)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--events", required=True)
    ap.add_argument("--engine-log")
    ap.add_argument("--critical-path")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    ev = [json.loads(x) for x in pathlib.Path(a.events).read_text().splitlines() if x.strip()]
    log = pathlib.Path(a.engine_log).read_text(errors="replace") if a.engine_log else None
    cp = json.loads(pathlib.Path(a.critical_path).read_text()) if a.critical_path else None
    res = verdict(ev, log, cp)
    text = json.dumps(res, indent=1, sort_keys=True)
    if a.json:
        pathlib.Path(a.json).write_text(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
