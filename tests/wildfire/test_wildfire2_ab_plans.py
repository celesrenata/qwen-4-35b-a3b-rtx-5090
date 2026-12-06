"""Plans A (G versus H reproduction matrix) and B (lifecycle-safe GPU timeline and node-level traces): structure, held-constant axes, lifecycle flags. Data only, no GPU."""
import json
import pathlib
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import gen_wildfire2_a as ga  # noqa: E402
import gen_wildfire2_b as gb  # noqa: E402
import profiler_lifecycle as pl  # noqa: E402
import wildfire2_matrix as wm  # noqa: E402
def test_committed_plan_files_match_their_generators():
    assert ga.main(["--check"]) == 0 and gb.main(["--check"]) == 0
@pytest.fixture(scope="module")
def plan_a():
    return ga.doc()
@pytest.fixture(scope="module")
def plan_b():
    return gb.doc()
def test_a1_is_the_priority_crossed_matrix_at_levels_1_and_2_at_one_configuration(plan_a):
    cells = {c["id"]: c for c in plan_a["cells"]}
    a1 = [cells[i] for i in plan_a["stages"]["A1"]["cells"]]
    assert {(c["matrix"]["workload"], c["engine_key"]) for c in a1} == {("G", "UP"), ("H", "UP"), ("G", "UPGL")}       # H x UPGL-off is the existing H-04 off arm
    assert all(c["workload"]["levels"] == [1, 2] and c["kv"] == "fp16" and c["workload"]["max_context"] == 8192 for c in a1)
    assert {c["workload"]["pattern"] for c in a1 if c["matrix"]["workload"] == "G"} == {"decode"} and {c["workload"]["pattern"] for c in a1 if c["matrix"]["workload"] == "H"} == {"conc"}
    assert a1[0]["matrix"]["workload"] == "G" and a1[0]["engine_key"] == "UP"                                          # the decisive cell goes first
    assert all(c["workload"]["levels"] == [1, 4, 6] for c in (cells[i] for i in plan_a["stages"]["A2"]["cells"]))
    assert not any(4 in c["workload"]["levels"] or 6 in c["workload"]["levels"] for c in a1)
def test_held_constant_axes_differ_only_in_engine_binary_and_pattern(plan_a):
    cells = {c["id"]: c for c in plan_a["cells"]}
    a1 = [cells[i] for i in plan_a["stages"]["A1"]["cells"]]
    def srv(c):
        return [a for a in c["argv"][c["argv"].index("--", c["argv"].index("--workloads")) + 1:]]
    base = srv(a1[0])
    for c in a1:
        s = srv(c)
        assert s[1:] == base[1:] and s[0] in ("${FOXFIRE_ENGINE_BIN_UP}", "${FOXFIRE_ENGINE_BIN_UPGL}")
        assert "--spec" in s and s[s.index("--spec") + 1] == "0" and s[s.index("--prefill") + 1] == "256" and s[s.index("--kv") + 1] == "fp16"
        assert c["env"] == {} and c["workload"]["spec"] == 0 and c["workload"]["seed"] == 20260101 and c["workload"]["repeats"] == 3
        assert (c["engine_key"] == "UPGL") == (s[0].endswith("UPGL}"))
def test_a3_splits_configuration_step_from_the_anchor_by_one_value_each(plan_a):
    cells = {c["id"]: c for c in plan_a["cells"]}
    a3 = [cells[i] for i in plan_a["stages"]["A3"]["cells"]]
    assert {(c["kv"], c["workload"]["max_context"]) for c in a3} == {("nvfp4", 8192), ("fp16", 16384)}
    assert all(c["engine_key"] == "UP" and c["matrix"]["workload"] == "G" for c in a3)
def test_eliminated_cells_carry_corrected_evidence_and_rules_are_pre_registered(plan_a):
    e = plan_a["eliminated_or_reused"]
    assert e["G x UP (nvfp4, 16384)"]["output_tok_s"]["2"] == 81.4 and e["H x UPGL-off (fp16, 8192)"]["output_tok_s"]["2"] == 461.2
    r = plan_a["rules"]
    assert r["scales"] == "R21 >= 1.30" and r["collapses"] == "R21 < 0.60" and all(k in r for k in ("R1", "R2", "R3", "R4", "actual_overlap"))
    assert 461.2 / 302.2 >= 1.30 and 81.4 / 312.3 < 0.60                                                           # the two existing anchors fall on the two sides of the thresholds
    assert all(s["budget_s"] <= 7200 and s["budget_s"] % 300 == 0 for s in plan_a["stages"].values())
def test_every_a_cell_has_the_actual_overlap_assertion_and_no_instrumentation(plan_a):
    for c in plan_a["cells"]:
        assert any("mean_active_decodes" in x for x in c["assertions"]) and any("no instrumentation variable" in x for x in c["assertions"])
def test_frozen_configs_differ_exactly_in_engine_kv_and_context():
    d = wm.frozen_config(ROOT / "results")
    if "error" in d["G"] or "error" in d["H"]:
        pytest.skip("frozen Campaign G/H cell files not present")
    g, h = d["G"]["server_argv"], d["H"]["server_argv"]
    diff = {i for i, (x, y) in enumerate(zip(g, h)) if x != y}
    assert len(g) == len(h) and {g[i] for i in diff} == {"${FOXFIRE_ENGINE_BIN_UP}", "16384", "nvfp4"} and {h[i] for i in diff} == {"${FOXFIRE_ENGINE_BIN_UPGL}", "8192", "fp16"}
def test_b_covers_levels_1_and_2_with_s0_and_mtp2_graph_and_node_with_matched_controls(plan_b):
    cells = {c["id"]: c for c in plan_b["cells"]}
    for g in ("B1", "B2"):
        cs = [cells[i] for i in plan_b["stages"][g]["cells"] if cells[i]["mode"] == "serve"]
        got = {(c["workload"]["spec"], c["workload"]["levels"][0], c["profiling_role"]["role"], (c.get("trace") or {}).get("graph_trace")) for c in cs}
        assert got == {(s, L, r, t) for s in (0, 2) for L in (1, 2) for r, t in (("unprofiled_control", None), ("profiled", "graph"), ("profiled", "node"))}
    assert {c["workload"]["levels"][0] for c in (cells[i] for i in plan_b["stages"]["B3"]["cells"]) if c["mode"] == "serve"} == {4}
    for c in (c for c in plan_b["cells"] if c["mode"] == "serve"):
        pair = cells[c["profiling_role"]["pair"]]
        assert pair["workload"]["spec"] == c["workload"]["spec"] and pair["workload"]["levels"] == c["workload"]["levels"] and pair["workload"]["repeats"] == c["workload"]["repeats"] and pair["kv"] == c["kv"]
        assert c["workload"]["max_context"] == pair["workload"]["max_context"] and c["env"].keys() == pair["env"].keys()
    assert {c["profiling_role"].get("declared_label") for c in plan_b["cells"] if (c.get("trace") or {}).get("graph_trace") == "node"} == {"diagnostic_only"}
    labels = [c for c in plan_b["cells"] if c["mode"] == "cpu"]        # one h_evidence.py classify step per stage reads the frozen copy of Campaign H's H-01 verdict
    assert [c["id"] for c in labels] == ["wf2b-b1-labels", "wf2b-b2-labels", "wf2b-b3-labels"] and all(gb.H01_VERDICT in c["argv"] and gb.H01_VERDICT in c["inputs"] for c in labels)
    import hashlib
    assert hashlib.sha256((gb.ROOT / gb.H01_VERDICT).read_bytes()).hexdigest() == gb.H01_VERDICT_SHA256
def test_b_every_profiled_cell_uses_the_lifecycle_safe_wrapper_and_explicit_stop(plan_b):
    n = 0
    for c in plan_b["cells"]:
        a = c["argv"]
        if "trace" not in c:
            assert "--profiled-server-argv0" not in a and not any("NSYS" in x for x in a)
            continue
        n += 1
        k = next(i for i, x in enumerate(a) if "NSYS" in x)
        assert pl.killing_wrapper_defect(a[k:]) is None and "--kill=none" in a[k:]
        assert a[a.index("--profiled-server-argv0") + 1] == "${FOXFIRE_ENGINE_BIN_UPGL}" and a[a.index("--capture-delay") + 1] == "32" and a[a.index("--capture-duration") + 1] == "10"
        outs = a[a.index("--trace-outputs") + 1].split(",")
        assert len(outs) == 2 and outs[0].endswith(".nsys-rep") and outs[1].endswith(".sqlite")
        assert any("qualified_eligible" in x for x in c["assertions"]) and c["trace"]["duration_s"] == 10
    assert n == 8 + 8 + 4                                                                    # B1, B2: 2 arms x 2 levels x (graph, node); B3: 2 arms x 1 level x 2
def test_b_burst_trains_cover_the_capture_window_with_margin_at_the_fastest_burst_time(plan_b):
    for c in (c for c in plan_b["cells"] if c["mode"] == "serve"):
        g, arm, L = c["group"], ("s0", "mtp2")[c["workload"]["spec"] == 2], c["workload"]["levels"][0]
        t = gb.BURST_S["B1" if g == "B3" else g][arm][L]
        train_end = gb.READY_S + gb.FIRST_BURST_EXTRA_S + c["workload"]["repeats"] * (t + gb.GAP_S)
        assert train_end >= gb.DELAY_S + gb.DURATION_S + gb.CAPTURE_MARGIN_S - 1e-9, c["id"]
        assert c["est_s"] <= c["worst_s"] <= 7200
    # Campaign H's frozen repeats (3 at 2 sessions) would end well before its own capture start at Campaign H speed
    assert gb.READY_S + gb.FIRST_BURST_EXTRA_S + 3 * (gb.BURST_S["B1"]["s0"][2] + gb.GAP_S) < gb.DELAY_S + 10
    assert all(s["budget_s"] <= 7200 and s["budget_s"] % 300 == 0 for s in plan_b["stages"].values())
def test_b_configurations_and_no_dflash_cell(plan_b):
    cells = {c["id"]: c for c in plan_b["cells"]}
    kvs = {g: {(cells[i]["kv"], cells[i]["workload"]["max_context"]) for i in s["cells"] if cells[i]["mode"] == "serve"} for g, s in plan_b["stages"].items()}
    assert kvs == {"B1": {("fp16", 8192)}, "B2": {("nvfp4", 16384)}, "B3": {("fp16", 8192)}}
    assert not any("dflash" in " ".join(c["argv"]).lower() for c in plan_b["cells"] + ga.doc()["cells"])
