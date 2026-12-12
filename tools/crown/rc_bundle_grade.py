#!/usr/bin/env python3
"""CROWN step 2 (RECLAMATION) grader. Reads the probe.json files of spec_probe_crown.py runs and prints, per arm and mode, the mean aggregate
tok/s over the cells, the repeat spread, and whether the greedy hashes equal the control's.  Usage:
  rc_bundle_grade.py perf DIR --ctl NAME --new NAME --mode spec0|dflash8 [--conc N]   # DIR/<arm>-r<k>/<mode>/probe.json ... see job script
Writes JSON to stdout: {"arms": {name: {"rates": [..per repeat..], "mean": x}}, "gain_pct": g, "noise_pct": n, "identity": bool, "repeatable": bool}.
repeatable = both new repeats exceed both ctl repeats (min new > max ctl)."""
import argparse, glob, json, pathlib, statistics, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); import identity_guard as guard
ap = argparse.ArgumentParser(); ap.add_argument("dir"); ap.add_argument("--ctl", required=True); ap.add_argument("--new", required=True)
ap.add_argument("--mode", required=True); ap.add_argument("--conc", type=int, default=None); ap.add_argument("--require-loaded", action="store_true")
a = ap.parse_args()
def load(arm):
    out = []
    for f in sorted(glob.glob(f"{a.dir}/{arm}-r*/probe.json")):
        p = json.load(open(f)); m = p["modes"].get(a.mode)
        if not m or not m.get("loaded"): out.append(None); continue
        cells = [c for c in m["cells"] if "error" not in c and (a.conc is None or c["conc"] == a.conc)]
        rate = statistics.mean(c["aggregate_tok_s"] for c in cells) if cells else None
        out.append({"rate": rate, "eq": {k: (v.get("sha") if guard.complete(v, require_finish=False) else None) for k, v in m["equivalence"].items()}   # an errored or zero-token record has no hash, "ncells": len(cells), "acc_pct": m.get("acc_pct"), "tpw": m.get("tokens_per_window"), "windows": m.get("windows")})
    return out
A, B = load(a.ctl), load(a.new)
res = {"arms": {}, "ok": True, "why": []}
for n, r in ((a.ctl, A), (a.new, B)):
    if not r or any(x is None or x["rate"] is None for x in r): res["ok"] = False; res["why"].append(f"{n}: a repeat did not load or has no cells")
    res["arms"][n] = {"rates": [x["rate"] if x else None for x in r], "mean": round(statistics.mean(x["rate"] for x in r if x and x["rate"]), 1) if any(x and x["rate"] for x in r) else None,
                      "acc_pct": [x["acc_pct"] if x else None for x in r], "tokens_per_window": [x["tpw"] if x else None for x in r]}
if res["ok"]:
    ca, cb = [x["rate"] for x in A], [x["rate"] for x in B]
    res["gain_pct"] = round(100 * (statistics.mean(cb) / statistics.mean(ca) - 1), 2)
    res["noise_pct"] = round(100 * (max(ca) - min(ca)) / statistics.mean(ca), 2)   # the control's own spread between repeats (A/A)
    res["repeatable"] = min(cb) > max(ca)
    ref = A[0]["eq"]; res["identity"] = all(x["eq"] == ref for x in A + B) and all(ref.values())
    res["identity_detail"] = {k: sorted({x["eq"].get(k) for x in A + B}) for k in ref} if not res["identity"] else "all equal"
json.dump(res, sys.stdout, indent=1); print()
