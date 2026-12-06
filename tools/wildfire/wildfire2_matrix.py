#!/usr/bin/env python3
"""Campaign G versus H concurrency discrepancy: the offline half of the controlled reproduction matrix (CPU only; reads raw evidence, writes one JSON beside the plan).
  wildfire2_matrix.py [--results DIR] [--out FILE]      per existing cell and level: absolute output tok/s, input tok/s, validated work, latency, and the ACTUAL overlapping
                                                        decode count (time-weighted over the saturation window), all through throughput_accounting.py; plus the configuration
                                                        and workload facts that differ between the two campaigns, read from the frozen cell files.
Every number is `server_decode_interval` basis (server committed tokens over the server's own decode interval) with the burst overlap gate; a burst below the gate is never a rate source."""
from __future__ import annotations
import argparse
import json
import pathlib
import statistics
import sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import throughput_accounting as ta  # noqa: E402
ROOT = HERE.parents[1]
OUT = ROOT / "results" / "wildfire" / "wildfire2" / "repro-matrix-offline.json"
# Existing cells that are spec-off 1/2/4/6-session decode bursts. (campaign, directory under raw, cell, engine, workload, KV, max context)
EXISTING = [
    ("G", "campaign-g-cg-w1-r1/raw/cg-w1-r1", "gl-a-s0-up", "UP 91d60ed1", "G decode (prompt (rep*level+i) mod N, 512 new)", "nvfp4", 16384),
    ("H", "campaign-h-ch-w1-r1/raw/run", "h04-conc-s0-off-upgl", "UPGL 19c488ac, instrumentation off", "H conc (prompt i, 512 new)", "fp16", 8192),
    ("H", "campaign-h-ch-w1-r1/raw/run", "h04-conc-s0-host-upgl", "UPGL 19c488ac, host events on", "H conc (prompt i, 512 new)", "fp16", 8192),
    ("H", "campaign-h-ch-w1-r1/raw/run", "h08-conc6-s0-host-upgl", "UPGL 19c488ac, host events on", "H conc (prompt i, 512 new)", "fp16", 8192),
]
def mean_active(accs: list[dict], w: tuple[float, float]) -> float | None:
    """Time-weighted mean number of requests whose own decode interval is active inside the window: the overlap actually executed, not the nominal level."""
    if not w or w[1] <= w[0]:
        return None
    return sum(max(0.0, min(a["decode_interval"][1], w[1]) - max(a["decode_interval"][0], w[0])) for a in accs) / (w[1] - w[0])
def level_rows(recs: list[dict], server_text: str | None) -> dict:
    accs = ta.account_cell(recs, server_text, one_token_per_event=True)
    groups: dict = {}
    for a in accs:
        groups.setdefault((a.get("level"), a.get("burst", 0)), []).append(a)
    by_level: dict = {}
    for (lv, b), g in sorted(groups.items(), key=lambda kv: (kv[0][0] or 0, kv[0][1])):
        ba = ta.burst_account(g, lv)
        w = tuple(ba["saturation_window"]) if ba["saturation_window"] else None
        wall = max(a["t_end"] for a in g) - min(a["t_submit"] for a in g)
        pre = ta.union(a["prefill_interval"] for a in g if "prefill_interval" in a)
        inp = sum(a.get("prefill_tokens", 0) or 0 for a in g)
        by_level.setdefault(lv, []).append({
            "burst": b, "nominal_sessions": lv, "valid": ba["overlap_ok"], "overlap": ba["overlap"], "mean_active_decodes": mean_active(g, w) if w else None,
            "output_tok_s_saturation": ba["aggregate_tok_s"], "output_tok_s_burst_wall": sum(a["generated_tokens"] for a in g) / wall if wall > 0 else None,
            "input_tok_s_prefill_union": inp / pre if pre > 0 else None, "input_tokens": inp, "prompt_tokens_each": sorted(a["prompt_tokens"] for a in g),
            "validated_tokens": sum(a["generated_tokens"] for a in g if "server_decode_tok_s" in a), "requests_validated": sum(1 for a in g if "server_decode_tok_s" in a),
            "requests": len(g), "finish_reasons": sorted({a["finish_reason"] for a in g}),
            "latency_e2e_s_median": statistics.median(a["t_end"] - a["t_submit"] for a in g), "ttft_server_s_median": ta.median(a.get("server_ttft_s") for a in g),
            "per_session_decode_tok_s_median": ta.median(a.get("server_decode_tok_s") for a in g), "wall_s": wall})
    out = {}
    for lv, rows in by_level.items():
        good = [r for r in rows if r["valid"]]
        pick = lambda k, rs: ta.median(r[k] for r in rs)          # noqa: E731
        out[str(lv)] = {"bursts": len(rows), "valid_bursts": len(good),
                        **{k: pick(k, good or rows) for k in ("output_tok_s_saturation", "output_tok_s_burst_wall", "input_tok_s_prefill_union", "latency_e2e_s_median", "ttft_server_s_median",
                                                              "per_session_decode_tok_s_median", "mean_active_decodes", "overlap")},
                        "validated_tokens_per_burst": pick("validated_tokens", good or rows), "requests_validated_per_burst": pick("requests_validated", good or rows),
                        "prompt_tokens_each_first_burst": rows[0]["prompt_tokens_each"], "finish_reasons": sorted({f for r in rows for f in r["finish_reasons"]}),
                        "rate_basis": "valid bursts" if good else "NO burst met the overlap gate: figures are descriptive only"}
    return out
def frozen_config(results: pathlib.Path) -> dict:
    """KV, context, prefill chunk, residency and max-running as frozen in the cell files, so the differences between the campaigns are read from the plans, not from memory."""
    out = {}
    for name, f, cid in (("G", "wildfire/gridlock/gridlock-cells.json", "gl-a-s0-up"), ("H", "wildfire/gridlock-h/cells.json", "h04-conc-s0-off-upgl")):
        p = results / f
        if not p.is_file():
            out[name] = {"error": f"{f} not present"}
            continue
        c = next((x for x in json.loads(p.read_text())["cells"] if x["id"] == cid), None)
        if c is None:
            out[name] = {"error": f"{cid} not in {f}"}
            continue
        argv = c["argv"]
        srv = argv[argv.index("--") + 1:]
        out[name] = {"cell": cid, "engine_key": c["engine_key"], "kv": c["kv"], "pattern": c["workload"]["pattern"], "max_context": c["workload"]["max_context"], "max_running": c["workload"]["max_running"],
                     "server_argv": srv, "env": c.get("env"), "seed": c["workload"]["seed"]}
    return out
def build(results: pathlib.Path) -> dict:
    cells = {}
    for camp, raw, cid, engine, wl, kv, ctx in EXISTING:
        d = results / raw / cid
        if not (d / "requests.json").is_file():
            cells[cid] = {"campaign": camp, "evidence": "insufficient", "reason": f"{d} not present"}
            continue
        recs = json.loads((d / "requests.json").read_text())
        so = d / "server.stdout"
        cells[cid] = {"campaign": camp, "engine": engine, "workload": wl, "kv": kv, "max_context": ctx, "evidence": "sufficient", "levels": level_rows(recs, so.read_text(errors="replace") if so.exists() else None)}
    return {"schema": "wildfire2-repro-matrix-offline-v1", "implementation": "tools/wildfire/wildfire2_matrix.py via tools/wildfire/throughput_accounting.py", "cells": cells,
            "frozen_config": frozen_config(results)}
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results", default=str(ROOT / "results"))
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args(argv)
    doc = build(pathlib.Path(a.results))
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    for cid, c in doc["cells"].items():
        if c.get("evidence") != "sufficient":
            print(f"{cid}: {c['evidence']} ({c.get('reason')})")
            continue
        for lv, r in c["levels"].items():
            print(f"{cid:26s} L{lv}: out {r['output_tok_s_saturation'] or 0:7.1f} tok/s  in {r['input_tok_s_prefill_union'] or 0:7.1f}  active {r['mean_active_decodes'] or 0:4.2f}  e2e {r['latency_e2e_s_median']:6.2f} s  "
                  f"per-session {r['per_session_decode_tok_s_median'] or 0:6.1f}  valid {r['valid_bursts']}/{r['bursts']}")
    return 0
if __name__ == "__main__":
    sys.exit(main())
