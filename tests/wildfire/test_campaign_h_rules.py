"""Campaign H preflight and runtime-gate rules (directive section 10 / plan E2): each rule has a violating fixture that fails, built by mutating the real Campaign H cells; the real cells pass."""
import copy
import json
import pathlib
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import preflight as pf  # noqa: E402
import runtime_gates as rg  # noqa: E402
CELLS = json.loads((ROOT / "results/wildfire/gridlock-h/cells.json").read_text())["cells"]
def cell(cid):
    return copy.deepcopy(next(c for c in CELLS if c["id"] == cid))
def with_checks(cid):
    return [cell(cid + "-prov"), cell(cid), cell(cid + "-repr")]
def errs(cells):
    return pf.campaign_h_errors(cells)
def test_the_real_cells_have_no_campaign_h_errors():
    assert errs(CELLS) == []
def test_instrumentation_variables_on_another_engine_are_rejected():
    c = cell("h01-host-mtp2-upgl")
    c["engine_key"] = "UPDF"
    assert any("only the UPGL engine implements them" in e for e in errs([c]))
def test_forced_proposals_are_rejected():
    cs = with_checks("h02-natural-gate-upgl")
    cs[1]["argv"] = cs[1]["argv"] + ["--spec-oracle"]
    assert any("forced or corrupted proposals" in e for e in errs(cs))
    cs = with_checks("h02-natural-gate-upgl")
    cs[1]["workload"]["forced_proposals"] = True
    assert any("declares forced proposals" in e for e in errs(cs))
def test_fewer_than_three_natural_windows_is_rejected():
    cs = with_checks("h02-natural-gate-upgl")
    cs[1]["workload"]["natural_windows_required"] = 2
    assert any("natural windows" in e for e in errs(cs))
    cs = with_checks("h02-natural-gate-upgl")
    a = cs[2]["argv"]
    a[a.index("--min-windows") + 1] = "1"
    assert any("--min-windows 1" in e for e in errs(cs))
def test_prompt_lookup_must_be_off_in_the_natural_gate():
    cs = with_checks("h02-natural-gate-upgl")
    a = cs[1]["argv"]
    i = a.index("--suffix-draft")
    del a[i:i + 2]
    assert any("prompt lookup must be off" in e for e in errs(cs))
def test_first_draft_capture_needs_an_explicit_cache_and_capture_on():
    cs = with_checks("h03-first-draft-upgl")
    a = cs[1]["argv"]
    i = a.index("--expert-cache")
    cs[1]["argv"] = a[:i] + ["--expert-cache", "auto"] + a[i + 2:]
    assert any("explicit slot count" in e for e in errs(cs))
    cs = with_checks("h03-first-draft-upgl")
    cs[1]["argv"] = cs[1]["argv"] + ["--no-capture", "--no-pool"]
    assert any("verifier needs" in e or "no CPU expert pool" in e or "capture and the CPU pool on" in e for e in errs(cs))
    cs = with_checks("h03-first-draft-upgl")
    cs[1]["workload"]["expert_cache"] = 4096
    assert any("differs from argv" in e for e in errs(cs))
def test_concurrency_needs_enough_slots_overlap_and_matched_precision():
    c = cell("h04-conc-s0-host-upgl")
    a = c["argv"]
    a[a.index("--max-running") + 1] = "2"
    assert any("sessions would queue" in e for e in errs([c]))
    c = cell("h04-conc-s0-host-upgl")
    c["workload"]["overlap_min"] = 0.5
    assert any("overlap requirement" in e for e in errs([c]))
    c = cell("h04-conc-s0-host-upgl")
    c["workload"]["kv"] = "nvfp4"
    assert any("fp16 KV" in e for e in errs([c]))
def test_a_profiled_cell_needs_an_identical_control_and_the_080_limit():
    cs = [cell("h04-ctl-s0-l2-upgl"), cell("h04-trace-s0-l2-upgl")]
    cs[0]["workload"]["levels"] = [4]
    assert any("identical workload" in e for e in errs(cs))
    cs = [cell("h04-ctl-s0-l2-upgl"), cell("h04-trace-s0-l2-upgl")]
    cs[1]["profiling_role"]["overhead_limit_ratio"] = 0.5
    assert any("overhead limit ratio" in e for e in errs(cs))
    assert any("is not among the cells" in e for e in errs([cell("h04-trace-s0-l2-upgl")]))
def test_a_node_level_trace_must_be_declared_diagnostic_before_it_runs():
    cs = [cell("h04-ctl-s0-l2-upgl"), cell("h04-node-s0-l2-upgl")]
    assert [e for e in errs(cs) if "node-level" in e] == []
    del cs[1]["profiling_role"]["declared_label"]
    assert any("diagnostic_only before it runs" in e for e in errs(cs))
def plan_cells(plan):
    return [copy.deepcopy(c) for c in CELLS if c["plan"] == plan]
def test_h01_must_write_the_verdict_and_later_instrumented_plans_must_read_it():
    h1 = plan_cells("H-01")
    assert errs(h1) == []
    assert any("no h01-verdict step" in e for e in errs([c for c in h1 if c["id"] != "h01-verdict"]))
    for plan in ("H-04", "H-05", "H-08"):
        cs = plan_cells(plan)
        assert [e for e in errs(h1 + cs) if "verdict" in e or "classif" in e] == [], plan
        no_reader = [c for c in cs if not (c["mode"] == "cpu" and any(str(x).endswith("h_evidence.py") for x in c["argv"]))]
        assert any("would not label them diagnostic_only" in e for e in errs(h1 + no_reader)), plan
        wrong = copy.deepcopy(cs)
        r = next(c for c in wrong if c["mode"] == "cpu")
        r["argv"][r["argv"].index("--verdict") + 1] = "/tmp/other.json"
        assert any("does not read H-01's verdict file" in e for e in errs(h1 + wrong)), plan
    cs = plan_cells("H-04")
    r = next(c for c in cs if c["mode"] == "cpu")
    i = next(n for n, x in enumerate(r["argv"]) if str(x).startswith("h04-conc-s0-host-upgl:"))
    del r["argv"][i - 1:i + 1]
    assert any("are not classified" in e for e in errs(plan_cells("H-01") + cs))
def test_decode_overlap_gate_passes_fails_and_is_inconclusive():
    ok = {"bursts": [{"level": 1, "overlap": 1.0}, {"level": 2, "overlap": 0.93}, {"level": 4, "overlap": 0.85}]}
    assert rg.gate_decode_overlap(ok)["result"] == rg.PASS
    low = {"bursts": [{"level": 2, "overlap": 0.93}, {"level": 4, "overlap": 0.4}]}
    g = rg.gate_decode_overlap(low)
    assert g["result"] == rg.FAIL and "level 4" in g["reasons"][0]
    assert rg.gate_decode_overlap({"bursts": [{"level": 2, "overlap": None}]})["result"] == rg.FAIL
    assert rg.gate_decode_overlap({"bursts": [{"level": 1, "overlap": 1.0}]})["result"] == rg.INCONCLUSIVE
    assert rg.gate_decode_overlap(None)["result"] == rg.INCONCLUSIVE
def test_the_concurrency_cells_get_the_overlap_gate_in_plan_gates(tmp_path):
    (tmp_path / "x").mkdir()
    (tmp_path / "x" / "report.json").write_text(json.dumps({"bursts": [{"level": 2, "overlap": 0.2}], "done_gate": {"result": "pass"}}))
    spec = {"commands": [{"id": "c", "argv": ["python3", "tools/wildfire/agent_load.py", "--out", str(tmp_path / "x"), "--burst", "conc", "--levels", "2"]}]}
    gates = {g["gate"]: g for g in rg.plan_gates(spec, str(tmp_path))}
    assert gates["decode-overlap"]["result"] == rg.FAIL
def test_conc_pattern_sends_the_same_prompt_and_budget_to_sequence_i_at_every_level():
    import agent_load as al
    first = {L: al.burst_requests("conc", L, r, 1, ROOT / "results/wildfire/firebreak/workloads") for L in (1, 2, 4, 6) for r in (0, 2)}
    for (L, items) in first.items():
        assert [x[0] for x in items] == [f"decode-{i}" for i in range(L)] and all(x[2] == 512 for x in items)
    assert first[(4)][1] == first[6][1] == first[2][1]
