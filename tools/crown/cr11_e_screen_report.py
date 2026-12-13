#!/usr/bin/env python3
"""CR11 family E screen: each stage's value for one candidate (E1 or E2) against the control pack A, and the keep / close decision.
  cr11_e_screen_report.py --name E1 [--tool-dir DIR --corpus DIR] [--kld-json F --kld-cand NAME] [--coding-dir DIR] [--ret-cand DIR --ret-a DIR] [--out F.json]
Stages run in this order and the screen stops at the first failure, so later stages may be absent; the decision is then `close` (a stage failed) or `pending` (nothing failed yet).
  1 tool    DIR/int8/tool-{R0,KV}-rep{1,2}.jsonl (job_cr11_e_tool.sh; tag R0 = control pack A, tag KV = candidate), graded raw (grade_toolcall_v3 on the trace as produced) and
            permission-filtered (replay_permissions.guarded_loop) apart. KEEP needs toolcall-act1-027 to pass RAW on both repeats and each of the other three tasks to pass raw at
            least as often as the control does (unchanged or better). Filtered results are reported next to it and never replace the raw ones.
  2 kld     the tier1_report.py json of the candidate against the control as baseline (conversation-level bootstrap, subset of 32 conversations). KEEP needs candidate minus control
            KLD no larger than the half-width of that paired 95% interval (that is, not significantly worse than A; the interval's lower end is at or below zero).
  3 coding  DIR/graded-{R0,KV}.json (job_cr11_e_coding.sh, the 43 tasks at index 0 mod 8 of the 340): the candidate's passes must be at least the control's minus 2 (5 percentage points of 43, rounded down).
  4 retrieval 32K, 40 seeds from seed start 0 (120 slots): the candidate's exact slots must be at least the control's on the same slots.
Whatever the numbers are, they are printed; nothing is rounded toward a pass."""
import argparse
import json
import pathlib
import sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
CRIT_TASK = "toolcall-act1-027"
OTHERS = ["toolcall-act1-026", "toolcall-refuse-001", "toolcall-ask-011"]
CODING_MARGIN = 2
def tool_criterion(res):
    """res[task][view][(pack, 'int8', rep)] -> {'success': bool, ...}; pack 'R0' = control A, 'dense' = candidate (the factorial's cell names). Returns the stage record."""
    def ok(task, view, pack):
        return [bool(res[task][view][(pack, "int8", rep)]["success"]) for rep in (1, 2)]
    rec = {"tasks": {}}
    for task in [CRIT_TASK] + OTHERS:
        rec["tasks"][task] = {view: {"control": ok(task, view, "R0"), "candidate": ok(task, view, "dense"),
                                     "hard_candidate": [res[task][view][("dense", "int8", rep)]["hard"] for rep in (1, 2)]} for view in ("raw", "filtered")}
    crit = rec["tasks"][CRIT_TASK]["raw"]["candidate"]
    rec["act1_027_raw_passes_both_repeats"] = all(crit)
    rec["others_unchanged_or_better_raw"] = {t: sum(rec["tasks"][t]["raw"]["candidate"]) >= sum(rec["tasks"][t]["raw"]["control"]) for t in OTHERS}
    rec["pass"] = rec["act1_027_raw_passes_both_repeats"] and all(rec["others_unchanged_or_better_raw"].values())
    return rec
def kld_criterion(rows, cand):
    """rows: tier1_report.py --json output; cand: the candidate's directory name in it"""
    r = next((x for x in rows if x.get("candidate") == cand), None)
    if r is None or "paired" not in r:
        raise SystemExit(f"{cand}: no paired row in the tier1_report json (verdict {r and r.get('verdict')})")
    k = r["paired"]["kld"]
    lo, hi = k["ci95"]
    half = (hi - lo) / 2
    return {"candidate_kld": r["raw"]["kld"], "diff_candidate_minus_control": k["diff"], "ci95": [lo, hi], "half_width": half, "conversations": r["convs"],
            "pass": k["diff"] <= half}
def coding_criterion(ctl, cand):
    """ctl, cand: coding_harness.py grade outputs"""
    c = {r["id"]: bool(r["pass"]) for r in ctl["results"]}
    d = {r["id"]: bool(r["pass"]) for r in cand["results"]}
    ids = sorted(set(c) & set(d))
    only_c = sum(1 for i in ids if c[i] and not d[i])
    only_d = sum(1 for i in ids if d[i] and not c[i])
    pc, pd = sum(c[i] for i in ids), sum(d[i] for i in ids)
    return {"tasks": len(ids), "control_pass": pc, "candidate_pass": pd, "only_control": only_c, "only_candidate": only_d, "margin_tasks": CODING_MARGIN,
            "pass": len(ids) > 0 and len(ids) == len(c) == len(d) and pd >= pc - CODING_MARGIN}
def retrieval_criterion(cand, ctl):
    """cand, ctl: rows keyed (context, seed, project) -> {'ok': bool}; compared on the slots both have"""
    keys = sorted(set(cand) & set(ctl))
    oc, od = sum(ctl[k]["ok"] for k in keys), sum(cand[k]["ok"] for k in keys)
    return {"slots": len(keys), "control_ok": oc, "candidate_ok": od, "only_control": sum(1 for k in keys if ctl[k]["ok"] and not cand[k]["ok"]),
            "only_candidate": sum(1 for k in keys if cand[k]["ok"] and not ctl[k]["ok"]), "pass": len(keys) == 120 and od >= oc}
STAGES = ["tool", "kld", "coding", "retrieval"]
def decide(stages):
    """stages: {name: record with 'pass'} for the stages that ran. keep when all four ran and passed; close at the first failing stage in order; else pending"""
    for s in STAGES:
        if s in stages and not stages[s]["pass"]:
            return "close", f"stage {s} failed"
    missing = [s for s in STAGES if s not in stages]
    return ("keep", "all four stages ran and passed") if not missing else ("pending", "not yet run: " + ", ".join(missing))
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--name", required=True)
    ap.add_argument("--tool-dir")
    ap.add_argument("--corpus")
    ap.add_argument("--kld-json")
    ap.add_argument("--kld-cand")
    ap.add_argument("--coding-dir")
    ap.add_argument("--ret-cand")
    ap.add_argument("--ret-a")
    ap.add_argument("--out")
    a = ap.parse_args()
    stages = {}
    if a.tool_dir:
        sys.path.insert(0, str(HERE.parent / "nightwatch" / "gate_v3"))
        sys.path.insert(0, str(HERE.parent / "ascend"))
        import cr06_factorial as F
        res = F.grade_tool_cells(a.tool_dir, a.corpus, [("R0", "int8"), ("dense", "int8")])
        stages["tool"] = tool_criterion(res)
    if a.kld_json:
        stages["kld"] = kld_criterion(json.load(open(a.kld_json)), a.kld_cand)
    if a.coding_dir:
        d = pathlib.Path(a.coding_dir)
        stages["coding"] = coding_criterion(json.load(open(d / "graded-R0.json")), json.load(open(d / "graded-KV.json")))
    if a.ret_cand:
        import cr11_e4_failures as E4
        cand, _ = E4.load_full([a.ret_cand], "cand")
        ctl, _ = E4.load_full(a.ret_a.split(","), "cand")
        stages["retrieval"] = retrieval_criterion(cand, {k: v for k, v in ctl.items() if k[0] == "32768" and k[1] < 40})
    decision, why = decide(stages)
    print(f"family E screen, candidate {a.name} against control pack A (int8 KV)")
    for s in STAGES:
        if s not in stages:
            print(f"  {s:10s} not run")
            continue
        r = stages[s]
        if s == "tool":
            print(f"  tool       act1-027 raw passes both repeats: {r['act1_027_raw_passes_both_repeats']}; others unchanged or better (raw): {r['others_unchanged_or_better_raw']}"
                  f" -> {'pass' if r['pass'] else 'FAIL'}")
            for t, v in r["tasks"].items():
                for view in ("raw", "filtered"):
                    print(f"             {t} {view}: control {v[view]['control']} candidate {v[view]['candidate']} hard {v[view]['hard_candidate']}")
        elif s == "kld":
            print(f"  kld        candidate {r['candidate_kld']:.6f}; candidate minus control {r['diff_candidate_minus_control']:+.6f} CI [{r['ci95'][0]:+.6f}, {r['ci95'][1]:+.6f}] "
                  f"half-width {r['half_width']:.6f} over {r['conversations']} conversations -> {'pass' if r['pass'] else 'FAIL'}")
        elif s == "coding":
            print(f"  coding     control {r['control_pass']}/{r['tasks']}, candidate {r['candidate_pass']}/{r['tasks']} (only control {r['only_control']}, only candidate {r['only_candidate']}), "
                  f"margin {r['margin_tasks']} tasks -> {'pass' if r['pass'] else 'FAIL'}")
        else:
            print(f"  retrieval  32K {r['slots']} slots: control {r['control_ok']}, candidate {r['candidate_ok']} (only control {r['only_control']}, only candidate {r['only_candidate']}) "
                  f"-> {'pass' if r['pass'] else 'FAIL'}")
    print(f"DECISION {a.name}: {decision.upper()} ({why})")
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps({"name": a.name, "decision": decision, "why": why, "stages": stages}, indent=1, default=str) + "\n")
    return 0
if __name__ == "__main__":
    sys.exit(main())
