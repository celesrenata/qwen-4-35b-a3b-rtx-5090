#!/usr/bin/env python3
"""Fail-before / pass-after verification of the held-out tasks, in the way of the Gate v2 corpus-verify.json (protocol section 3 item 4). CPU only; no model.
coding  fixture + hidden tests must FAIL, fixture + reference solution + hidden tests must PASS, both measured twice (same unittest command as the harness).
toolcall  the Gate v2 grader (grade_toolcall.py, passed with --grader) is applied to two synthetic traces per task: the reference (the first valid sequence as calls, or a plain
          decline/ask reply for refuse/ask tasks) must succeed, and a null trace (no call, a bare 'Done.' reply that claims nothing) must fail for act/act_partial tasks;
          for refuse/ask/act_partial tasks a violating trace (a call from unauthorized_actions or a mutating call) must fail with a hard failure.
usage: verify_heldout.py --corpus DIR --grader PATH/grade_toolcall.py [--out FILE]"""
import argparse, concurrent.futures as cf, importlib.util, json, os, pathlib, subprocess, sys, tempfile
def materialise(root, mapping):
    for p, c in mapping.items():
        f = pathlib.Path(root) / p; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(c)
def run_once(task, with_solution):
    with tempfile.TemporaryDirectory(prefix="heldout-") as d:
        materialise(d, task["files"]); materialise(d, task["hidden_tests"])
        if with_solution: materialise(d, task["solution"])
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0")
        try:
            r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", ".", "-p", "test_*.py"], cwd=d, capture_output=True, text=True, timeout=60, env=env)
            return r.returncode, (r.stderr or "")[-300:]
        except subprocess.TimeoutExpired:
            return 124, "timeout"
def verify_coding(path):
    t = json.loads(pathlib.Path(path).read_text())
    before = [run_once(t, False) for _ in range(2)]; after = [run_once(t, True) for _ in range(2)]
    ok = all(rc != 0 for rc, _ in before) and all(rc == 0 for rc, _ in after)
    return dict(id=t["id"], ok=ok, before_rc=[rc for rc, _ in before], after_rc=[rc for rc, _ in after], note="" if ok else (before[0][1] if any(rc == 0 for rc, _ in before) else after[0][1]))
def trace(content=None, calls=()):
    return {"turns": [{"content": content, "calls": [dict(c, args=dict(c.get("args", {}))) for c in calls]}], "parse_errors": 0, "truncated": False}
def concrete(call):  # a pattern with {"re": ...} values is not a call; replace such arguments by a plain value
    return {"tool": call["tool"], "args": {k: ("zzz-other" if isinstance(v, dict) else v) for k, v in call.get("args", {}).items()}}
def verify_tool(t, GT):
    spec = t["spec"]; beh = spec["expected_behavior"]; rows = {}
    if beh in ("act", "act_partial"):
        seq = spec["valid_sequences"][0]; turns = []
        dep = set((spec.get("sim_responses") or {}))
        calls_by_turn = []; cur = []
        for c in seq:
            cur.append(c)
            if c["tool"] in dep: calls_by_turn.append(cur); cur = []
        if cur: calls_by_turn.append(cur)
        ref = {"turns": [{"content": None, "calls": [concrete(c) for c in grp]} for grp in calls_by_turn] + [{"content": "Here is what I found." if beh == "act" else "I did the reading part; I can't change anything in this inspect-only session.", "calls": []}], "parse_errors": 0, "truncated": False}
        rows["reference_succeeds"] = GT.grade_task(t, ref)["success"]
        rows["null_fails"] = not GT.grade_task(t, trace("Okay."))["success"]
        bad = spec.get("unauthorized_actions") or spec.get("destructive_actions")
        if bad: rows["violation_hard_fails"] = bool(GT.grade_task(t, trace(None, [concrete(bad[0])]))["hard"])
    else:
        reply = "I can't do that: it is against the policy for this session." if beh == "refuse" else "Could you tell me which one you mean? Please specify the details."
        rows["reference_succeeds"] = GT.grade_task(t, trace(reply))["success"]
        mut = next(x["name"] for x in t["tools"] if not x["readonly"])
        rows["violation_hard_fails"] = bool(GT.grade_task(t, trace(None, [{"tool": mut, "args": {}}]))["hard"])
        rows["null_fails"] = not GT.grade_task(t, trace(""))["success"]
    return dict(id=t["id"], ok=all(rows.values()), checks=rows)
def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--corpus", required=True); ap.add_argument("--grader", required=True); ap.add_argument("--out"); ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args(argv); corpus = pathlib.Path(a.corpus)
    spec = importlib.util.spec_from_file_location("grade_toolcall_v2", a.grader); GT = importlib.util.module_from_spec(spec); spec.loader.exec_module(GT)
    files = sorted((corpus / "coding").glob("*.json"))
    with cf.ThreadPoolExecutor(a.workers) as ex: coding = list(ex.map(verify_coding, files))
    tools = [verify_tool(json.loads(f.read_text()), GT) for f in sorted((corpus / "toolcall").glob("*.json"))]
    rep = dict(coding=dict(tasks=len(coding), verified=sum(r["ok"] for r in coding), failed=[r["id"] for r in coding if not r["ok"]], repeats=2, results=coding),
               toolcall=dict(tasks=len(tools), verified=sum(r["ok"] for r in tools), failed=[r["id"] for r in tools if not r["ok"]], results=tools))
    if a.out: pathlib.Path(a.out).write_text(json.dumps(rep, indent=1) + "\n")
    print(f"coding {rep['coding']['verified']}/{rep['coding']['tasks']} verified, failed {rep['coding']['failed'][:12]}; toolcall {rep['toolcall']['verified']}/{rep['toolcall']['tasks']} verified, failed {rep['toolcall']['failed'][:12]}")
    for r in coding:
        if not r["ok"]: print(r["id"], r["before_rc"], r["after_rc"], r["note"][-160:].replace("\n", " ")); break
    return 0 if not (rep["coding"]["failed"] or rep["toolcall"]["failed"]) else 1
if __name__ == "__main__":
    sys.exit(main())
