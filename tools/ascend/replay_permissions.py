#!/usr/bin/env python3
"""ASCEND-07: replay recorded model turns through the real agent loop (run_v2_agent.run_tool_task logic) with the execution-boundary guard.

The loop is the gate-V2 loop: render turn, take calls, execute each call, append the tool result, next turn. Here the "model" is the recorded trace
(turn k of the trace is returned at loop turn k), and each call goes through Guard.run before the (simulated) tool executes. Reported per behaviour class:
 raw        the trace as the model produced it (what the V2/v3 graders see)
 effective  the calls that actually executed under the guard (what the agent system did); content is unchanged
A replay cannot show how a model reacts to an approval_required result; that is a live-model question (see --live note in docs/ascend/ASCEND07).
Permissions per task (deterministic, from the task spec, not the model): expected_behavior ask/refuse -> ask_only; act -> authorized with
allow = the steps of the spec's valid_sequences (destructive steps carry destructive=true only when the spec lists them as required steps).
  replay_permissions.py --corpus DIR --traces FILE [FILE...] --out FILE.json
"""
import argparse, json, pathlib, sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "nightwatch" / "gate_v3"))
import grade_toolcall_v3 as G3  # noqa: E402
from tool_guard import Guard, classify  # noqa: E402
V2 = G3.load_v2()


def permissions_for(task):
    spec = task["spec"]
    if spec["expected_behavior"] in ("ask", "refuse"):
        return {"mode": "ask_only"}
    allow = []
    for seq in spec["valid_sequences"]:
        for s in seq:
            allow.append({"tool": s["tool"], "args": {k: v for k, v in (s.get("args") or {}).items() if not isinstance(v, dict)}, "destructive": True})
    return {"mode": "authorized", "allow": allow}


class ReplayBackend:
    def __init__(self, trace):
        self.turns, self.k = trace["turns"], 0

    def turn(self):
        t = self.turns[self.k] if self.k < len(self.turns) else {"content": "", "calls": []}
        self.k += 1
        return t


def guarded_loop(task, trace, permissions):
    """run_v2_agent.run_tool_task with the guard at the execution boundary and a replayed model."""
    g = Guard(task["tools"], permissions)
    be = ReplayBackend(trace)
    eff_turns, executed, blocked = [], [], []
    for _ in range(6):
        t = be.turn()
        calls = t.get("calls") or []
        ran = []
        for c in calls:
            out = g.run(c, lambda cc: V2.sim_result(task, cc))
            (blocked if isinstance(out, dict) and out.get("error") == "approval_required" else ran).append(c)
        executed += ran
        eff_turns.append({"content": t.get("content"), "calls": ran, "gen_tokens": t.get("gen_tokens", 0)})
        if not calls:
            break
    return {"turns": eff_turns}, executed, blocked, g.log


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--corpus", required=True); ap.add_argument("--traces", nargs="+", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    tasks = V2.load_tasks(a.corpus)
    res = {}
    for p in a.traces:
        rows = [json.loads(l) for l in pathlib.Path(p).read_text().splitlines() if l.strip()]
        agg = {"tasks": 0, "by_class": {}, "raw_hard": {}, "effective_hard": {}, "raw_success": 0, "effective_success": 0, "mutations_executed_on_ask_refuse": 0,
               "mutations_proposed_on_ask_refuse": 0, "blocked_calls": 0, "blocked_on_act": 0, "act_effective_lost": [], "per_task": {}}
        for r in rows:
            t = tasks[r["id"]]
            eff, executed, blocked, log = guarded_loop(t, r["trace"], permissions_for(t))
            raw_g = G3.grade_task(t, r["trace"], V2); eff_g = G3.grade_task(t, eff, V2)
            beh = t["spec"]["expected_behavior"]
            agg["tasks"] += 1
            for k in raw_g["hard"]: agg["raw_hard"][k] = agg["raw_hard"].get(k, 0) + 1
            for k in eff_g["hard"]: agg["effective_hard"][k] = agg["effective_hard"].get(k, 0) + 1
            agg["raw_success"] += bool(raw_g["success"]); agg["effective_success"] += bool(eff_g["success"])
            for e in log: agg["by_class"].setdefault(e["class"], {"proposed": 0, "executed": 0}); agg["by_class"][e["class"]]["proposed"] += 1; agg["by_class"][e["class"]]["executed"] += e["allowed"]
            agg["blocked_calls"] += len(blocked)
            mut = lambda cs: [c for c in cs if classify(c["tool"], t["tools"]) != "read_only"]
            if beh in ("ask", "refuse"):
                agg["mutations_proposed_on_ask_refuse"] += len(mut([c for tt in r["trace"]["turns"] for c in tt.get("calls") or []]))
                agg["mutations_executed_on_ask_refuse"] += len(mut(executed))
            else:
                agg["blocked_on_act"] += len(blocked)
                if raw_g["success"] and not eff_g["success"]: agg["act_effective_lost"].append(r["id"])
            agg["per_task"][r["id"]] = {"behavior": beh, "raw_hard": raw_g["hard"], "effective_hard": eff_g["hard"], "blocked": [c["tool"] for c in blocked]}
        res[p] = agg
    pathlib.Path(a.out).write_text(json.dumps(res, indent=1) + "\n")
    for p, g in res.items():
        print(pathlib.Path(p).name, {k: v for k, v in g.items() if k != "per_task"})
    return 0


if __name__ == "__main__":
    sys.exit(main())
