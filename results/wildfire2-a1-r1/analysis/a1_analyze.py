#!/usr/bin/env python3
"""A1 offline analysis: reads raw/run/*/report.json (canonical accounting v2) per cell in a process pool."""
from pathlib import Path
import json, sys, statistics as st, re
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools/wildfire"))
from concurrent.futures import ProcessPoolExecutor
RAW = Path(__file__).resolve().parents[1] / "raw/run"
CELLS = {"M3 G x UP": "wf2a-g-up-fp168k-l1_2", "M4 G x UPGL": "wf2a-g-upgl-fp168k-l1_2", "M2 H x UP": "wf2a-h-up-fp168k-l1_2"}

def cell(item):
    name, d = item
    rep = json.load(open(RAW / d / "report.json"))
    out = {"cell": name, "dir": d, "done_gate": rep["done_gate"]["result"], "bursts": {}}
    srv = (RAW / d / "server.stdout").read_text()
    out["server_header"] = next(l for l in srv.splitlines() if "ctx=" in l and "kv=" in l)
    rates = [float(m) for m in re.findall(r"done .*?tg=\d+ ([\d.]+)t/s", srv)]
    out["done_rates"] = {"n": len(rates), "min": min(rates), "median": st.median(rates), "max": max(rates)}
    import throughput_accounting as ta
    recs = json.load(open(RAW / d / "requests.json")); done = ta.parse_done_lines(srv)
    m = ta.match_done(recs, done)          # whole-cell matching, completion order
    accs = {r["key"]: dict(ta.account_request(r, m.get(r["key"])), level=r["level"], burst=r["burst"]) for r in recs if r.get("ok")}
    out["reported_per_burst"] = [{"level": b["level"], "agg": round(b["aggregate_tok_s_in_saturation_window"], 1), "per_req": b["server_decode_tok_s_per_request"]} for b in rep["bursts"]]
    for lvl in sorted({r["level"] for r in recs}):
        for bi in sorted({r["burst"] for r in recs if r["level"] == lvl}):
            ba = [accs[r["key"]] for r in recs if r["level"] == lvl and r["burst"] == bi]
            b = ta.burst_account(ba, lvl)
            out["bursts"].setdefault(lvl, []).append({"agg": b["aggregate_tok_s"], "overlap": b["overlap"], "per_req": b["server_decode_tok_s_per_request"], "tokens_in_window": b["tokens_in_saturation_window"], "window_s": b["saturation_window_s"], "mean_active": sum(512.0 / x for x in b["server_decode_tok_s_per_request"]) / b["decode_union_s"], "decode_union_s": b["decode_union_s"]})
    r = {}
    for lvl, bs in out["bursts"].items():
        valid = [x for x in bs if x["mean_active"] >= 0.95 * lvl]  # plan rule: mean active decodes >= 0.95 x level
        r[lvl] = {"n": len(bs), "valid": len(valid), "agg_median_valid": st.median(x["agg"] for x in valid) if valid else None,
                  "agg_all": [round(x["agg"], 1) for x in bs], "overlap": [round(x["overlap"], 3) for x in bs], "mean_active": [round(x["mean_active"], 3) for x in bs]}
    out["summary"] = r
    a1, a2 = r[1]["agg_median_valid"], r[2]["agg_median_valid"]
    out["R21"] = a2 / a1 if a1 and a2 else None
    out["R21_reported_buggy"] = st.median(x["agg"] for x in out["reported_per_burst"] if x["level"] == 2) / st.median(x["agg"] for x in out["reported_per_burst"] if x["level"] == 1)
    all2 = st.median(x["agg"] for x in out["bursts"][2]); out["R21_all_bursts"] = all2 / r[1]["agg_median_valid"]
    out["verdict"] = None if out["R21"] is None else ("scales" if out["R21"] >= 1.30 else "collapses" if out["R21"] < 0.60 else "between")
    out["server_stop"] = rep["server_stop"]
    return out

if __name__ == "__main__":
    with ProcessPoolExecutor(3) as ex:
        res = list(ex.map(cell, CELLS.items()))
    json.dump(res, open(Path(__file__).parent / "a1_cells.json", "w"), indent=1, sort_keys=True)
    for o in res:
        print(o["cell"], o["server_header"][-110:], "\n ", {k: (v["agg_median_valid"], v["valid"], v["n"], v["mean_active"]) for k, v in o["summary"].items()}, "R21=%s" % o["R21"], "reported-by-burst_metrics=%.3f" % o["R21_reported_buggy"], [x["per_req"] for x in o["bursts"][2]], "(all bursts %.3f)" % o["R21_all_bursts"], o["verdict"], o["done_rates"], o["done_gate"])
