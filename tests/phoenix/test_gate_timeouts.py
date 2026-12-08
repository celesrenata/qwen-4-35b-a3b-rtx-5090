"""The gate-timeout defect (10 s gate killed BREAKOUT W1 gate-B and CUDA135 gate-E, nsys sqlite parse 42.5 s) must not come back in any plan generated after it was fixed."""
import copy
import json
import pathlib
import sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "phoenix"))
import gate_timeouts as gt  # noqa: E402
W1 = "results/phoenix/breakout/frozen/breakout-frozen-plans.json"
def _plan(path, i=0):
    return gt.plans_of(json.loads((ROOT / path).read_text()))[i]
def test_policy_outlasts_the_measured_nsys_parse():
    assert gt.GATE_NSYS_S >= 4 * gt.MEASURED_NSYS_PARSE_S and gt.GATE_S >= 30 and gt.SMALL_S >= 30
def test_the_recorded_w1_plan_has_the_defect_and_the_check_names_gate_b():
    bad = gt.undersized(_plan(W1))                       # frozen history: gate-B (nsys) carries 10 s
    assert any("gate-B timeout 10" in m and f"< {gt.GATE_NSYS_S} s" in m for m in bad), bad
    assert gt.required_s(_plan(W1))["gate-B"] == gt.GATE_NSYS_S and gt.required_s(_plan(W1))["gate-final"] == gt.SMALL_S
def test_raising_every_gate_to_the_policy_clears_the_check_and_one_short_gate_fails_it():
    plan = copy.deepcopy(_plan(W1))
    need = gt.required_s(plan)
    for c in plan["cells"]:
        if c["step"] in need:
            c["timeout_s"] = need[c["step"]]
    assert gt.undersized(plan) == []
    next(c for c in plan["cells"] if c["step"] == "gate-B")["timeout_s"] = gt.GATE_NSYS_S - 1
    assert len(gt.undersized(plan)) == 1
def test_no_new_frozen_plan_carries_an_undersized_gate():
    """Every frozen-plans file that is not historical (for example CONVERGENCE's after it rebases onto this branch) must satisfy the policy."""
    bad = []
    for f in sorted((ROOT / "results" / "phoenix").rglob("*frozen-plans*.json")):
        rel = str(f.relative_to(ROOT))
        if rel not in gt.HISTORICAL_FROZEN:
            for p in gt.plans_of(json.loads(f.read_text())):
                bad += [f"{rel}: {m}" for m in gt.undersized(p)]
    assert bad == []
def test_historical_list_names_only_files_that_exist():
    assert all((ROOT / p).is_file() for p in gt.HISTORICAL_FROZEN)
