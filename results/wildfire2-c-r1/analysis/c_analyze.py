#!/usr/bin/env python3
"""Plan C offline reconciliation (independent of dflash2_reconcile.py): per-request/pass accounting, position gaps/overlaps, off/on identity."""
import json, sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
RAW = Path(__file__).resolve().parents[1] / "raw/run"
CELLS = ["wf2c-ids-on-upw2", "wf2c-ids-off-upw2"]

def load(cell):
    recs = [json.loads(l) for l in open(RAW / cell / "proposals.jsonl")]
    reasons = Counter()
    for l in open(RAW / cell / "reasons.jsonl"):
        reasons[json.loads(l).get("ev")] += 1
    return recs, reasons

def analyze(cell):
    recs, reasons = load(cell)
    wins = [r for r in recs if "window" in r]
    res = {"cell": cell, "windows": len(wins), "events": dict(Counter(r.get("ev", "window") for r in recs)), "reasons_events": dict(reasons)}
    res["committed_total"] = sum(len(w["committed"]) for w in wins)
    res["accepted_total"] = sum(w["accepted"] for w in wins)
    res["offered_total"] = sum(len(w["proposals"]) for w in wins)
    res["sources"] = dict(Counter(w["source"] for w in wins))
    res["window_ids_contiguous"] = [w["window"] for w in wins] == list(range(len(wins)))
    if "req" not in wins[0]:      # identities off: v1 records carry none
        res["identity_fields"] = False
        return res
    res["identity_fields"] = True
    by = defaultdict(list)
    for w in wins:
        by[w["req"]].append(w)
    reqs = {}
    for q, ws in sorted(by.items()):
        kept = sum(w["kept"] for w in ws); emitted = sum(w["emitted"] for w in ws)
        gaps = []
        for a, b in zip(ws, ws[1:]):
            d = b["pos"] - (a["pos"] + a["kept"])
            if d: gaps.append({"after_window": a["window"], "pass_a": a["pass"], "pass_b": b["pass"], "delta": d})
        passes = {}
        for p in sorted({w["pass"] for w in ws}):
            pw = [w for w in ws if w["pass"] == p]
            passes[p] = {"windows": len(pw), "kept": sum(w["kept"] for w in pw), "ends_windows": [w["window"] for w in pw if w["ends"]],
                         "entry_windows": [w["window"] for w in pw if w["entry"]], "accepted": sum(w["accepted"] for w in pw), "offered": sum(len(w["proposals"]) for w in pw),
                         "accepted_kept": sum(min(w["accepted"], w["kept"]) for w in pw)}
        reqs[q] = {"windows": len(ws), "kept": kept, "emitted": emitted, "logged_committed": sum(len(w["committed"]) for w in ws),
                   "position_discontinuities": gaps, "passes": passes, "fallback": sum(w["fallback"] for w in ws),
                   "pass_ends": [r for r in recs if r.get("ev") == "pass_end" and r["req"] == q], "pass_begins": [r for r in recs if r.get("ev") == "pass_begin" and r["req"] == q]}
    res["requests"] = reqs
    return res

def compare(on, off):
    a = [json.loads(l) for l in open(RAW / on / "proposals.jsonl")]
    b = [json.loads(l) for l in open(RAW / off / "proposals.jsonl")]
    wa = [r for r in a if "window" in r]; wb = [r for r in b if "window" in r]
    keys = ("window", "pos", "T", "source", "proposals", "sampled", "accepted", "committed", "target_rows")
    diff = [i for i, (x, y) in enumerate(zip(wa, wb)) if any(x.get(k) != y.get(k) for k in keys)]
    oa = json.load(open(RAW / on / "outputs.json")); ob = json.load(open(RAW / off / "outputs.json"))
    ra = json.load(open(RAW / on / "report.json")); rb = json.load(open(RAW / off / "report.json"))
    return {"windows_on": len(wa), "windows_off": len(wb), "window_field_diffs": len(diff), "first_diff": diff[:1], "outputs_identical": oa == ob,
            "usage_identical": {k: ra["requests"][k]["usage"] == rb["requests"][k]["usage"] for k in ra["requests"]},
            "committed_token_ids_identical": [x["committed"] for x in wa] == [x["committed"] for x in wb], "off_has_identity_fields": "req" in wb[0], "on_has_identity_fields": "req" in wa[0]}

if __name__ == "__main__":
    with ProcessPoolExecutor(3) as ex:
        f = ex.submit(compare, *CELLS); res = list(ex.map(analyze, CELLS)); cmp = f.result()
    out = {"cells": res, "off_vs_on": cmp}
    json.dump(out, open(Path(__file__).parent / "c_reconcile.json", "w"), indent=1, sort_keys=True)
    on = res[0]
    print(json.dumps({k: v for k, v in on.items() if k != "requests"}, sort_keys=True)); print(json.dumps(res[1], sort_keys=True)[:600]); print(json.dumps(cmp))
    for q, r in on["requests"].items():
        print(q, {k: v for k, v in r.items() if k not in ("pass_ends", "pass_begins")})
        print("   pass_begin", [(x["pass"], x["batch"]) for x in r["pass_begins"]], "pass_end", [(x["pass"], x["batch"], x["produced"], x["windows"]) for x in r["pass_ends"]])
