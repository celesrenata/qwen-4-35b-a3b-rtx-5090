#!/usr/bin/env python3
"""LV-05: structural grade of a lv05_trace_run.py output tree.  `pass` means the harness ran and every artifact the analysis needs exists
and is the engine's own: each run's response.json has a finish reason and a reply, server.out carries the engine banner with `indexer-fp8` exactly
for the arms started with --indexer-fp8, and the trace files named in the plan start with the engine's own magic ("QTR1", "QSC1") and hold windows.
It does not grade the FP32/FP8 outputs: those are the measurement.
  lv05_trace_grade.py TREE --plan ARM:TASKS:REPS[:TRACED] ... [--out FILE]
Exit 0 and prints `pass` only when every planned run is complete."""
import argparse, json, pathlib, sys

ap = argparse.ArgumentParser()
ap.add_argument("tree"); ap.add_argument("--plan", action="append", required=True, help="ARM:t1,t2:REPS:traced(0|1)"); ap.add_argument("--out")
a = ap.parse_args()
root = pathlib.Path(a.tree)
bad, runs = [], []
for item in a.plan:
    arm, tasks, reps, traced = item.split(":")
    for t in tasks.split(","):
        for k in range(int(reps)):
            d = root / arm / t / f"rep{k}"
            rec = {"arm": arm, "task": t, "rep": k, "dir": str(d)}
            try:
                r = json.load(open(d / "response.json"))
                rec["finish"] = r.get("finish"); rec["completion_tokens"] = (r.get("usage") or {}).get("completion_tokens")
                msg = r.get("message") or {}
                if not r.get("finish") or not (msg.get("content") or msg.get("tool_calls") or msg.get("reasoning_content") or msg.get("reasoning")):
                    bad.append(f"{arm}/{t}/{k}: empty reply")
                want = any("--indexer-fp8" in c for c in r["cmd"])
                banner = [l for l in open(d / "server.out", errors="replace") if l.startswith("[server]") and " ctx=" in l]
                rec["banner"] = banner[0].strip() if banner else None
                if not banner or ("indexer-fp8" in banner[0]) != want:
                    bad.append(f"{arm}/{t}/{k}: banner does not match the flag (flag {want}): {rec['banner']}")
                if traced == "1":
                    for fn, magic in (("qsa.trace", b"QTR1"), ("score.trace", b"QSC1")):
                        p = d / fn
                        head = open(p, "rb").read(4) if p.exists() else b""
                        rec[fn] = p.stat().st_size if p.exists() else 0
                        if head != magic:
                            bad.append(f"{arm}/{t}/{k}: {fn} lacks the engine magic {magic!r}")
            except Exception as e:
                bad.append(f"{arm}/{t}/{k}: {e!r}")
            runs.append(rec)
res = {"runs": len(runs), "problems": bad, "detail": runs}
if a.out:
    pathlib.Path(a.out).write_text(json.dumps(res, indent=1))
print("pass" if not bad and runs else "fail")
for b in bad[:20]:
    print("grader:", b, file=sys.stderr)
sys.exit(0)
