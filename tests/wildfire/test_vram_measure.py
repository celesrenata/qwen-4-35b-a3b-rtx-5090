"""vram_measure.py on the real G-01 step samples and engine log, and on synthetic timelines."""
import json
import pathlib
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import vram_measure as vm  # noqa: E402
D = ROOT / "results/campaign-g-cg-w1-r1/raw/cg-w1-r1"
def rows(used, total=32607.0, dt=0.5):
    return [{"t_s": round(i * dt, 3), "used_mib": u, "total_mib": total} for i, u in enumerate(used)]
def test_g01_measured_memory():
    text = (D / "g-01-loader-verification-v1/g01-bf16-updf.stdout.gpu.jsonl").read_text()
    log = next((D / "g01-bf16-updf/home").glob("**/engine.log")).read_text()
    r = vm.measure(vm.load_samples(text), log)
    assert r["baseline_used_mib"] == 992.0 and r["peak_used_mib"] == 22798.0 and r["min_free_mib"] == 9809.0 and r["pass"] is True
    assert [round(e["delta_mib"]) for e in r["allocation_events"]] == [4066, 17286, 322, -21806]
    assert r["engine_reported_free_mib"] == 9483 and r["steady_free_mib"] == 9853.0 and r["smi_free_minus_engine_free_mib"] == 370.0
    assert r["engine_free_minus_derived_mib"] == pytest.approx(9483 - 9656.5) and r["derived_margin_mib"] == 8632.5
def test_minimum_free_below_the_reserve_fails():
    used = [1000] * 5 + [8000] * 5 + [32000] * 15 + [1000] * 3
    r = vm.measure(rows(used))
    assert r["pass"] is False and any("safety reserve" in x for x in r["reasons"]) and r["min_free_mib"] == 607.0
def test_too_few_samples_or_no_allocation_event_fails():
    assert vm.measure(rows([1000] * 5))["pass"] is False
    r = vm.measure(rows([1000] * 30))
    assert r["pass"] is False and any("no allocation event" in x for x in r["reasons"])
def test_small_rises_are_not_allocation_events_and_runs_are_merged():
    ev = vm.allocation_events(rows([1000, 1050, 1100, 1500, 2500, 2500, 2400, 900]))
    assert [round(e["delta_mib"]) for e in ev] == [1400, -1500]
def test_cli(tmp_path):
    p = tmp_path / "s.gpu.jsonl"
    p.write_text("".join(json.dumps(r) + "\n" for r in rows([1000] * 5 + [20000] * 30 + [1000] * 3)))
    assert vm.main(["check", "--gpu-jsonl", str(p), "--json", str(tmp_path / "o.json")]) == 0
    assert vm.main(["check", "--gpu-jsonl", str(tmp_path / "missing")]) == 1
