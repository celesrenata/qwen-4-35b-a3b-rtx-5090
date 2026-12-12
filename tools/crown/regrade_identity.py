#!/usr/bin/env python3
"""Offline re-grade of stored greedy-identity records with identity_guard (CROWN up3 #2378 audit).
usage: regrade_identity.py ROOT [ROOT...] [--fails]
Walks every *.json under each ROOT, takes every dict that carries a "sha" (a probe or matrix request record) and reports per top-level
run directory: records, records that carry finish_reason, complete with finish_reason required, complete when it is not (older records),
and the incomplete ones (file, key path, reason).  Records without finish_reason cannot be proven complete: they are counted as
'unverified' when the other checks (no error, completion_tokens > 0) pass."""
import json, os, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); import identity_guard as g
def walk(o, path=""):
    if isinstance(o, dict):
        if "sha" in o and any(k in o for k in ("completion_tokens", "error", "finish_reason")): yield path, o
        for k, v in o.items(): yield from walk(v, f"{path}/{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o): yield from walk(v, f"{path}[{i}]")
def grade(root):
    runs = {}
    for dp, _, fs in os.walk(root):
        for f in fs:
            if not f.endswith(".json"): continue
            p = pathlib.Path(dp) / f
            try: d = json.load(open(p))
            except Exception: continue
            rel = p.relative_to(root).parts; run = "/".join(rel[:2]) if rel[0] in ("rc", "up2") else "/".join(rel[:3])
            r = runs.setdefault(run, {"records": 0, "with_finish": 0, "complete": 0, "unverified": 0, "bad": []})
            for kp, rec in walk(d):
                r["records"] += 1; r["with_finish"] += "finish_reason" in rec
                w = g.why(rec)
                if w is None: r["complete"] += 1
                elif w == "no finish_reason" and g.complete(rec, require_finish=False): r["unverified"] += 1
                else: r["bad"].append(f"{'/'.join(rel)}{kp}: {w}")
    return runs
if __name__ == "__main__":
    out = {}
    for root in [a for a in sys.argv[1:] if not a.startswith("--")]: out.update(grade(root))
    for run, r in sorted(out.items()):
        print(f"{run}\trecords={r['records']} with_finish={r['with_finish']} complete={r['complete']} unverified(no finish_reason, otherwise ok)={r['unverified']} incomplete={len(r['bad'])}")
        if "--fails" in sys.argv:
            for b in r["bad"][:40]: print("   BAD", b)
