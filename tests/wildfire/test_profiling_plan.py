"""Profiling overhead gate, clean-shutdown record and the collection recipe."""
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import profiling_plan as pp  # noqa: E402
G = ROOT / "results" / "campaign-g-cg-w1-r1" / "raw" / "cg-w1-r1"
def cell(tmp_path, rc=0, killed=False, stopped=True):
    (tmp_path / "server.stdout").write_text("[server] s0 done\n" + ("[server] stopped\n" if stopped else ""))
    (tmp_path / "report.json").write_text(json.dumps({"server_stop": {"returncode": rc, "killed_after_grace": killed}}))
    return tmp_path
def test_three_x_slowdown_is_diagnostic_only_and_1_2x_with_clean_shutdown_is_quantitative(tmp_path):
    assert pp.overhead_verdict(300.0, 100.0)["verdict"] == "diagnostic_only"
    v = pp.overhead_verdict(120.0, 100.0)
    assert v["verdict"] == "quantitative" and v["slowdown"] == pytest.approx(1.2)
    assert pp.evidence_label(cell(tmp_path), 120.0, 100.0)["label"] == "quantitative"
def test_limit_is_inclusive_and_missing_rates_are_diagnostic():
    assert pp.overhead_verdict(100.0, 80.0)["verdict"] == "quantitative" and pp.overhead_verdict(100.0, 79.9)["verdict"] == "diagnostic_only"
    for u, p in ((None, 1.0), (0.0, 1.0), (1.0, None)):
        assert pp.overhead_verdict(u, p)["verdict"] == "diagnostic_only"
def test_a_killed_server_or_missing_stopped_line_is_diagnostic_only(tmp_path):
    for kw in (dict(rc=-9, killed=True), dict(stopped=False), dict(rc=1)):
        lab = pp.evidence_label(cell(tmp_path, **kw), 120.0, 100.0)
        assert lab["label"] == "diagnostic_only" and lab["shutdown"]["clean"] is False and lab["reasons"]
    assert pp.clean_shutdown(tmp_path / "nowhere")["clean"] is False
    with pytest.raises(ValueError):
        pp.require_label("quantitative", cell(tmp_path, rc=-9, killed=True), 120.0, 100.0)
    assert pp.require_label("diagnostic_only", cell(tmp_path, rc=-9, killed=True))["label"] == "diagnostic_only"
def test_campaign_g_traces_are_diagnostic_only_whatever_the_rates():
    for arm in ("s0", "mtp2"):
        d = G / f"gl-trace-{arm}-up"
        if not (d / "report.json").is_file():
            pytest.skip(f"Campaign G cell not present: {d}")
        lab = pp.evidence_label(d, 161.0, 54.0)
        assert lab["label"] == "diagnostic_only" and lab["shutdown"]["server_stop"]["returncode"] == -9
def test_recipe_wrapper_is_warm_bounded_and_narrow():
    argv, out = pp.nsys_wrapper("c1", "/runs", 90, 30)
    assert "--trace=cuda" in argv and "--delay=90" in argv and "--duration=30" in argv and "--sample=none" in argv and "--cuda-graph-trace=graph" in argv
    assert not any("osrt" in a or "nvtx" in a for a in argv) and out == ["/runs/c1/c1.nsys-rep", "/runs/c1/c1.sqlite"]
    for bad in ((0, 30), (90, 0), (90, 61)):
        with pytest.raises(ValueError):
            pp.nsys_wrapper("c1", "/runs", *bad)
def test_recipe_covers_every_directive_decision_and_native_counters_name_their_fields():
    assert {"warm_before_collection", "bounded_interval", "domains", "scheduler_events", "matched_control", "slowdown_reported", "clean_shutdown", "overhead_gate",
            "native_counters_first"} <= set(pp.RECIPE)
    assert all(r["event_field"] and r["status"] in ("emitted", "planned") for r in pp.NATIVE_COUNTER_MAP)
def test_cli(tmp_path, capsys):
    assert pp.main(["label", "--cell", str(cell(tmp_path)), "--unprofiled-tok-s", "120", "--profiled-tok-s", "100"]) == 0
    assert json.loads(capsys.readouterr().out)["label"] == "quantitative"
    assert pp.main(["wrapper", "--cell", "x", "--delay", "0"]) == 2
def test_collection_tooling_encodes_the_recipe_and_leaves_the_frozen_cells_alone():
    import gen_gridlock_cells as gg
    ctl, tr = gg.lowoverhead_cells("s0")
    assert gg.main(["--check"]) == 0                                   # Campaign G's frozen cells are unchanged
    assert ctl["profiling_role"]["pair"] == tr["id"] and tr["profiling_role"]["pair"] == ctl["id"] and "wrapper" not in ctl
    strip = lambda c: {k: v for k, v in c.items() if k in ("workload", "arm", "kv", "engine_key", "mode")}      # noqa: E731
    assert strip(ctl) == strip(tr)                                      # identical workload, precision and engine
    argv = tr["argv"]
    assert "--trace=cuda" in argv and "--delay=75" in argv and "--duration=30" in argv and not any("osrt" in a for a in argv)
    assert tr["profiling_role"]["overhead_limit_ratio"] == pp.OVERHEAD_LIMIT_RATIO and any("stopped" in a for a in tr["assertions"])
def test_report_refuses_an_unbacked_quantitative_trace_label(tmp_path):
    import gridlock_report as gr
    t = tmp_path / "t.json"
    t.write_text(json.dumps({"label": "quantitative", "label_evidence": {"label": "diagnostic_only"}}))
    assert gr.main(["--cell", str(tmp_path), "--trace", f"6={t}"]) == 2
    t.write_text(json.dumps({"label": "diagnostic_only"}))
    assert gr.trace_facts({"label": "diagnostic_only"})["evidence_label"] == "diagnostic_only" and "evidence_label" not in gr.trace_facts({})
