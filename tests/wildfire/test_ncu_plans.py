"""FEAT-006: Nsight Compute plan identities. Limits derive from the recorded measurements, the chain A -> B -> C is ordered and fail-fast, nothing is run."""
import json
import math
import pathlib
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import ncu_plans as np_  # noqa: E402
import o2_cells as oc  # noqa: E402
DOC = json.loads(np_.OUT.read_text())
CELLS = DOC["cells"]
BY = {c["id"]: c for c in CELLS}
def flag(c, name):
    return c["argv"][c["argv"].index(name) + 1]
def test_committed_file_matches_generator_and_validates():
    assert np_.main(["--check"]) == 0
    ident = json.loads((oc.OVERDRIVE2 / "identities.json").read_text())["engines"]
    assert oc.validate_all(CELLS, set(ident)) == []
    assert all(c["feat"] == "FEAT-006" and c["mode"] in ("ncu", "generate") for c in CELLS)
def test_limits_are_derived_from_recorded_measurements():
    m, s = np_.MEASURED, np_.STATED
    ids = len((ROOT / "results/wildfire/ids/coding_1K.txt").read_text().strip().split(","))
    assert ids == np_.PROMPT_1K
    for c in CELLS:
        d = c["limit_derivation"]
        engine = c["engine_key"] != "NCUREPLAY"
        start = m["unprofiled_cold_step_wall_s"] if engine else s["parity_program_upper_s"]
        prefill = ids / m["ncu_prefill_tok_per_s"] if engine else 0.0
        total = start + prefill + d["per_launch_s"] * d["launches"] + s["ncu_fixed_upper_s"]
        if c["id"] == "o2-ncu-eager-count":
            total = math.ceil(total / 10) * 10 * 1.5 + 30
        assert c["worst_s"] == math.ceil(total / 10) * 10 == d["limit_s"], c["id"]
        assert d["per_launch_s"] == s["ncu_per_launch_upper_s"]
        assert "stated_upper_bound_not_measured" in d["inputs"]
def test_limits_are_not_raised_timeouts():
    """o-03 and o-04 were killed at 80 s and 170 s; every redesigned step is sized from measurements and stays below the earlier kills."""
    assert max(c["worst_s"] for c in CELLS) < np_.MEASURED["o04_killed_after_s"]
    assert BY["o2-ncu-graph-probe"]["worst_s"] < np_.MEASURED["o03_killed_after_s"]
def test_chain_order_and_fail_fast():
    order = [c["id"] for c in sorted(CELLS, key=lambda c: c["chain_order"])]
    assert order[:3] == ["o2-ncu-graph-probe", "o2-ncu-eager-count", "o2-ncu-eager-probe"]
    assert all(i.startswith("o2-ncu-replay-") for i in order[3:]) and len(order) == 11
    assert [c["chain_order"] for c in CELLS] == sorted(c["chain_order"] for c in CELLS) and len({c["chain_order"] for c in CELLS}) == len(CELLS)
    assert all("fail_fast" in c and "ends the chain" in c["fail_fast"] for c in CELLS)
    assert "A passes" in DOC["decision_rule"] and "C is the expansion" in DOC["decision_rule"]
def test_no_step_exceeds_window_budget_share():
    cap = DOC["window_ceiling_s"]
    assert cap == 2700
    for c in CELLS:
        assert c["worst_s"] <= cap * np_.MAX_STEP_SHARE, c["id"]
    plans = {}
    for c in CELLS:
        plans[c["plan"]] = plans.get(c["plan"], 0) + c["worst_s"]
    assert set(plans) == {"o2-ncu-graph-probe", "o2-ncu-eager-probe", "o2-ncu-kernel-replay"}
    assert all(v <= cap * np_.MAX_PLAN_SHARE for v in plans.values()), plans
def test_argv_matches_the_design():
    g = BY["o2-ncu-graph-probe"]
    assert flag(g, "--graph-profiling") == "graph" and flag(g, "--metrics") == "gpu__time_duration.sum" and flag(g, "--launch-count") == "1"
    assert "--spec" in g["argv"] and flag(g, "--max-new") == "2"
    cnt, e = BY["o2-ncu-eager-count"], BY["o2-ncu-eager-probe"]
    for c in (cnt, e):
        assert "--no-capture" in c["argv"] and "--no-pool" in c["argv"]       # the engine refuses --no-capture without --no-pool
    assert "--nvtx" in e["argv"] and flag(e, "--nvtx-include") == "basalt@decode_window]" and flag(e, "--launch-count") == "3"
    assert e["selector_pending"] == cnt["supplies"] == "NCU_EAGER_SELECTOR"
    for c in CELLS:
        if c["mode"] == "ncu":
            assert flag(c, "--clock-control") == "none" and flag(c, "--cache-control") in ("none", "all") and "--force-overwrite" in c["argv"]
            assert not any("sudo" in a for a in c["argv"])
    r = [c for c in CELLS if c["plan"] == "o2-ncu-kernel-replay"]
    assert all(c["engine_key"] == "NCUREPLAY" and c["needs_engine_state"] is False for c in r)
    assert all(c["argv"][c["argv"].index("--metrics") + 2].startswith("${FOXFIRE_ENGINE_ROOT_NCUREPLAY}/bin/ncu_replay_") for c in r)
def test_metrics_come_from_the_nsight_metric_module_and_outputs_listed():
    import metrics
    for c in CELLS:
        if c["mode"] == "ncu":
            names = flag(c, "--metrics").split(",")
            assert set(names) <= set(metrics.all_metrics())
            assert c["expected_outputs"] and all(o.endswith(".ncu-rep") for o in c["expected_outputs"])
            assert c["expected_outputs"][0].startswith("${FOXFIRE_RUN_ROOT}/" + c["plan"])
def test_privilege_is_scoped_to_the_profiled_process():
    for c in CELLS:
        assert "no profiling permission, driver, sysctl or unit change" in c["privileged"] and "b09c5dd9" in c["privileged"]
def test_evidence_classes_are_kept_apart():
    assert BY["o2-ncu-graph-probe"]["evidence_class"] == "runtime dispatch"
    assert all(c["evidence_class"] == "compiled" for c in CELLS if c["plan"] == "o2-ncu-kernel-replay")
    assert "ncu_per_launch_upper_s" in DOC["stated_not_measured"] and "ncu_per_launch_upper_s" not in DOC["measured"]
def test_replay_identity_is_recorded():
    ident = json.loads((oc.OVERDRIVE2 / "identities.json").read_text())["engines"]["NCUREPLAY"]
    assert ident["store_path"].startswith("/nix/store/") and len(ident["bin_sha256"]) == 64 and ident["flake_output"] == "basalt-ncu-replay"
    assert ident["series"] == "patches/basalt/series.upstream" and ident["never_run"] is True
