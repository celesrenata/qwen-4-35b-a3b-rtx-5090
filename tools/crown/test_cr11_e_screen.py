"""cr11_e_screen_report.py criteria and decision on synthetic inputs."""
import pathlib
import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import cr11_e_screen_report as R
def res(cand27=(True, True), cand26=(True, True), ctl26=(True, True)):
    def cell(ok):
        return {"success": ok, "hard": [] if ok else ["h"]}
    out = {}
    for t in [R.CRIT_TASK] + R.OTHERS:
        out[t] = {v: {} for v in ("raw", "filtered")}
        for v in out[t]:
            for rep in (1, 2):
                c = cand27 if t == R.CRIT_TASK else cand26 if t == "toolcall-act1-026" else (True, True)
                k = ctl26 if t == "toolcall-act1-026" else (False, False) if t == R.CRIT_TASK else (True, True)
                out[t][v][("dense", "int8", rep)] = cell(c[rep - 1])
                out[t][v][("R0", "int8", rep)] = cell(k[rep - 1])
    return out
def test_tool_needs_act1_027_raw_on_both_repeats():
    assert R.tool_criterion(res())["pass"] is True
    assert R.tool_criterion(res(cand27=(True, False)))["pass"] is False
def test_tool_other_task_worse_than_control_fails():
    r = R.tool_criterion(res(cand26=(True, False)))
    assert r["act1_027_raw_passes_both_repeats"] and r["others_unchanged_or_better_raw"]["toolcall-act1-026"] is False and r["pass"] is False
    assert R.tool_criterion(res(cand26=(False, False), ctl26=(False, False)))["pass"] is True
def row(d, lo, hi):
    return [{"candidate": "e1", "convs": 32, "raw": {"kld": 0.07}, "paired": {"kld": {"diff": d, "ci95": [lo, hi]}}}]
def test_kld_not_worse_than_half_width():
    assert R.kld_criterion(row(0.0005, -0.0005, 0.0015), "e1")["pass"] is True     # diff 0.0005 <= half 0.001
    assert R.kld_criterion(row(0.0020, 0.0005, 0.0035), "e1")["pass"] is False     # significantly worse
    assert R.kld_criterion(row(-0.002, -0.003, -0.001), "e1")["pass"] is True
def test_coding_margin_and_task_set():
    g = lambda ids, bad: {"results": [{"id": i, "pass": i not in bad} for i in ids]}
    ids = [f"t{i}" for i in range(43)]
    assert R.coding_criterion(g(ids, set()), g(ids, {"t1", "t2"}))["pass"] is True
    assert R.coding_criterion(g(ids, set()), g(ids, {"t1", "t2", "t3"}))["pass"] is False
    assert R.coding_criterion(g(ids, set()), g(ids[:40], set()))["pass"] is False
def test_retrieval_not_below_control():
    keys = [("32768", s, f"p{i}") for s in range(40) for i in range(3)]
    ctl = {k: {"ok": True} for k in keys}
    cand = {k: {"ok": True} for k in keys}
    assert R.retrieval_criterion(cand, ctl)["pass"] is True
    cand[keys[0]] = {"ok": False}
    assert R.retrieval_criterion(cand, ctl)["pass"] is False
    ctl[keys[0]] = {"ok": False}
    assert R.retrieval_criterion(cand, ctl)["pass"] is True
def test_decision_stops_at_first_failure():
    assert R.decide({"tool": {"pass": False}}) == ("close", "stage tool failed")
    assert R.decide({"tool": {"pass": True}})[0] == "pending"
    assert R.decide({s: {"pass": True} for s in R.STAGES})[0] == "keep"
    assert R.decide({"tool": {"pass": True}, "kld": {"pass": False}})[0] == "close"
