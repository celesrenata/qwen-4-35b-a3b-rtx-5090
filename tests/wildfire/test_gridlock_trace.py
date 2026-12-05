"""GRIDLOCK trace analyzer on synthetic nsys-schema sqlite fixtures (tests/wildfire/fixtures/gridlock): batched, per-session, prefill-blocking, graph-lost.
No GPU, no Nsight binary."""
import json
import pathlib
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
sys.path.insert(0, str(ROOT / "tools" / "wildfire" / "nsight"))
import gridlock_trace as gt  # noqa: E402
import parse_nsys as pn  # noqa: E402
FX = ROOT / "tests" / "wildfire" / "fixtures" / "gridlock"
CASES = ("batched", "per-session", "prefill-blocking", "graph-lost")
def build(tmp_path, case):
    spec = json.loads((FX / f"{case}.json").read_text())
    db, ev = tmp_path / f"{case}.sqlite", tmp_path / f"{case}.jsonl"
    gt.synth(spec, db, ev)
    return spec, pn.load(str(db)), gt.load_events(ev)
@pytest.mark.parametrize("case", CASES)
def test_each_fixture_gets_its_path_and_its_causes_with_the_event_log(tmp_path, case):
    spec, tr, ev = build(tmp_path, case)
    rep = gt.analyze(tr, ev, layers=spec["layers"])
    assert rep["target_path"]["path"] == spec["expect"]["path"]
    assert sorted(rep["supported"]) == sorted(spec["expect"]["supported"])
    assert set(rep["candidates"]) == set(gt.CANDIDATES)
    assert rep["candidates"]["expert_scheduling"]["verdict"] == "unknown"          # never inferred without the event log's expert counters
@pytest.mark.parametrize("case", CASES)
def test_without_events_the_gap_segmentation_and_active_count_still_decide_the_path(tmp_path, case):
    spec, tr, _ = build(tmp_path, case)
    rep = gt.analyze(tr, None, active=6, layers=spec["layers"])
    assert rep["n_iterations"] == len(spec["iterations"]) and rep["target_path"]["path"] == spec["expect"]["path"]
    assert gt.analyze(tr, None, active=None, layers=spec["layers"])["target_path"]["path"] == "unknown"
def test_per_iteration_report_fields(tmp_path):
    spec, tr, ev = build(tmp_path, "per-session")
    it = gt.analyze(tr, ev, layers=spec["layers"])["iterations"][0]
    assert it["active"] == 6 and it["serviced"] == 6 and it["target_invocations"] == 6 and it["router_launches"] == 6 * spec["layers"]
    assert it["kernel_launches"] == 6 * spec["layers"] * 2 and it["verify_rows_per_seq"] == 1 and it["packed_rows"] == 6
    assert it["graph_fraction"] == 1.0 and it["gpu_busy_ns"] + it["gpu_idle_ns"] == it["wall_ns"] and it["kind"] == "decode"
    assert set(it["families"]) == {"dm_*", "other"}
def test_busy_time_is_a_union_not_a_sum(tmp_path):
    spec, tr, ev = build(tmp_path, "batched")
    rep = gt.analyze(tr, ev, layers=spec["layers"])
    assert rep["gpu_busy_union_ms"] <= rep["kernel_sum_ms"] + 1e-9 and "never used as wall time" in rep["note"]
def test_window_and_copy_helpers():
    tr = pn.Trace(kernels=[pn.Kernel("a", 0, 10, 1), pn.Kernel("b", 5, 20, 2), pn.Kernel("c", 30, 40, 1)],
                  copies=[pn.Copy("H2D", 0, 10, 100, 1), pn.Copy("H2D", 5, 15, 50, 1), pn.Copy("D2D", 30, 31, 8, 1)], syncs=[pn.Span("s", 18, 32)])
    w = pn.window(tr, 0, 25)
    assert [k.name for k in w.kernels] == ["a", "b"] and len(w.syncs) == 1 and len(w.copies) == 2
    assert pn.copy_ns_by_kind(tr.copies) == {"D2D": {"bytes": 8, "n": 1, "union_ns": 1}, "H2D": {"bytes": 150, "n": 2, "union_ns": 15}}
def test_cli(tmp_path):
    spec = FX / "per-session.json"
    db, ev, out = tmp_path / "t.sqlite", tmp_path / "e.jsonl", tmp_path / "r.json"
    assert gt.main(["synth", "--spec", str(spec), "--out", str(db), "--events-out", str(ev)]) == 0
    assert gt.main(["analyze", "--sqlite", str(db), "--events", str(ev), "--layers", "4", "--json", str(out)]) == 0
    assert json.loads(out.read_text())["target_path"]["path"] == "per-session"
    assert gt.main(["analyze", "--sqlite", str(tmp_path / "missing.sqlite")]) == 2
