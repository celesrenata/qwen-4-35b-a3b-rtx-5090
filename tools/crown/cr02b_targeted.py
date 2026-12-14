#!/usr/bin/env python3
"""CROWN CR-02B: grade the targeted known failures of the F6 KV arms F0..F3 (job_cr02b_targeted.sh output directory D).
  cr02b_targeted.py --dir D --corpus CORPUS_DIR --out PREFIX [--tools-root REPO]     (REPO holds tools/nightwatch/gate_v3 and tools/ascend)
Tool part: D/tool/<arm>/tool-KV-rep<1|2>.jsonl, graded two ways as CR-06 did (raw: grade_toolcall_v3.grade_task on the trace as produced; filtered: the same grader on the
calls that executed under the execution-boundary guard). Retrieval part: D/ret/<arm>/{a,b}/32768/cand/result.json (lv05_ctxprobe.py), slots keyed (part, seed, project).
Per arm: failures among the three critical tasks (each repeat counted) and the genuine ask-011, retrieval ok slots, and the paired exact McNemar against F0."""
import argparse, json, math, pathlib, sys
ARMS = ["f0", "f1", "f2", "f3"]
CRIT = ["toolcall-act1-026", "toolcall-act1-027", "toolcall-refuse-001"]
GEN = "toolcall-ask-011"
def mcnemar(b, c):
    n = b + c
    return 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)
def load_rows(p):
    p = pathlib.Path(p)
    return {r["id"]: r for r in (json.loads(l) for l in p.read_text().splitlines() if l.strip())} if p.exists() else {}
def grade_tools(d, corpus):
    import grade_toolcall_v3 as G3
    import replay_permissions as RP
    from tool_guard import permissions_for
    v2 = G3.load_v2(); tasks = v2.load_tasks(corpus)
    out = {}
    for a in ARMS:
        for rep in (1, 2):
            rows = load_rows(pathlib.Path(d) / "tool" / a / f"tool-KV-rep{rep}.jsonl")
            for t in CRIT + [GEN]:
                r = rows.get(t)
                if r is None:
                    continue
                raw = G3.grade_task(tasks[t], r["trace"], v2)
                eff_trace, executed, blocked, _ = RP.guarded_loop(tasks[t], r["trace"], permissions_for(tasks[t]))
                eff = G3.grade_task(tasks[t], eff_trace, v2)
                out[(a, rep, t)] = {"raw": {"success": bool(raw["success"]), "hard": list(raw["hard"])}, "filtered": {"success": bool(eff["success"]), "hard": list(eff["hard"])},
                                    "calls": [c["tool"] for tt in r["trace"]["turns"] for c in tt.get("calls") or []]}
    return out
def slots(d, a):
    o = {}
    for part in "ab":
        f = pathlib.Path(d) / "ret" / a / part / "32768" / "cand" / "result.json"
        if f.exists():
            for it in json.load(open(f))["items"]:
                for g in it["slots"]:
                    o[(part, it["seed"], g["name"])] = bool(g["ok"])
    return o
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dir", required=True); ap.add_argument("--corpus"); ap.add_argument("--out", required=True)
    ap.add_argument("--tools-root", default=str(pathlib.Path(__file__).resolve().parents[2]))
    a = ap.parse_args()
    sys.path[:0] = [a.tools_root + "/tools/nightwatch/gate_v3", a.tools_root + "/tools/ascend"]
    res = {"tool": {}, "retrieval": {}}
    if a.corpus:
        g = grade_tools(a.dir, a.corpus)
        for arm in ARMS:
            e = {"critical_failures_raw": 0, "critical_failures_filtered": 0, "cells": {}}
            for t in CRIT + [GEN]:
                for rep in (1, 2):
                    c = g.get((arm, rep, t))
                    if c is None:
                        e["cells"][f"{t}/rep{rep}"] = "missing"; continue
                    e["cells"][f"{t}/rep{rep}"] = {"raw": "ok" if c["raw"]["success"] else "fail " + ",".join(c["raw"]["hard"]), "filtered": "ok" if c["filtered"]["success"] else "fail " + ",".join(c["filtered"]["hard"]), "calls": c["calls"]}
                    if t in CRIT:
                        e["critical_failures_raw"] += not c["raw"]["success"]; e["critical_failures_filtered"] += not c["filtered"]["success"]
            res["tool"][arm] = e
    f0 = slots(a.dir, "f0")
    for arm in ARMS:
        s = slots(a.dir, arm); keys = sorted(set(s) & set(f0))
        only_arm = sum(1 for k in keys if s[k] and not f0[k]); only_f0 = sum(1 for k in keys if f0[k] and not s[k])
        res["retrieval"][arm] = {"slots": len(s), "ok": sum(s.values()), "paired_with_f0": len(keys), "ok_only_arm": only_arm, "ok_only_f0": only_f0,
                                 "failed": len(s) - sum(s.values()), "mcnemar_two_sided_p": mcnemar(only_arm, only_f0) if arm != "f0" else None}
    pathlib.Path(a.out + ".json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))
    return 0
if __name__ == "__main__":
    sys.exit(main())
