"""rank_optimizations.py: ranks only measured, single-axis candidates; the score is checkable by hand."""
import json
import pathlib
import subprocess
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "wildfire"))
import rank_optimizations as ro  # noqa: E402


def item(**kw):
    base = {"id": "x", "measured_bottleneck": {"source": "nsys", "evidence_path": "results/wildfire/campaign/frozen-plans.json", "metric": "decode kernel busy share",
                                               "share_of_step_time": 0.4},
            "intervention": "i", "sm120_capability": "c", "mechanism": "m", "numerical_risk": "r", "memory_impact": "none", "implementation": "impl",
            "measurement_method": "wf", "promotion_criteria": "pc", "axis": "kernel", "changes": ["kernel"], "expected_speedup": 2.0, "p_promote": 0.5, "validation_gpu_hours": 2.0}
    base.update(kw)
    return base


def test_score_matches_the_hand_computation():
    r = ro.rank([item()], root=REPO)["ranked"][0]
    gain = 1 / (0.6 + 0.4 / 2) - 1                       # Amdahl: 1.25 - 1
    assert r["throughput_gain"] == pytest.approx(gain) and gain == pytest.approx(0.25)
    assert r["score"] == pytest.approx(gain * 0.5 / 2.0)
    assert ro.rank([item()], root=REPO, baseline_tasks_per_gpu_hour=12)["ranked"][0]["score"] == pytest.approx(12 * 0.25 * 0.5 / 2.0)


def test_ordering_by_score_and_ties_by_id():
    items = [item(id="slow", validation_gpu_hours=8), item(id="fast", validation_gpu_hours=1), item(id="b", validation_gpu_hours=4), item(id="a", validation_gpu_hours=4)]
    res = ro.rank(items, root=REPO)
    assert [r["id"] for r in res["ranked"]] == ["fast", "a", "b", "slow"] and [r["rank"] for r in res["ranked"]] == [1, 2, 3, 4]


def test_more_speedup_share_or_probability_never_lowers_the_score():
    base = ro.rank([item()], root=REPO)["ranked"][0]["score"]
    for kw in ({"expected_speedup": 3.0}, {"p_promote": 0.9}, {"validation_gpu_hours": 1.0},
               {"measured_bottleneck": item()["measured_bottleneck"] | {"share_of_step_time": 0.6}}):
        assert ro.rank([item(**kw)], root=REPO)["ranked"][0]["score"] > base


@pytest.mark.parametrize("bad,why", [
    ({"measured_bottleneck": None}, "missing field: measured_bottleneck"),
    ({"measured_bottleneck": {"source": "register_count", "evidence_path": "x", "metric": "regs", "share_of_step_time": 0.3}}, "not a measurement"),
    ({"measured_bottleneck": {"source": "novelty", "evidence_path": "x", "metric": "m", "share_of_step_time": 0.3}}, "not a measurement"),
    ({"measured_bottleneck": {"source": "sass", "evidence_path": "x", "metric": "m", "share_of_step_time": 0.3}}, "not a measurement"),
    ({"measured_bottleneck": {"source": "nsys", "evidence_path": "x", "metric": "m", "share_of_step_time": None}}, "share_of_step_time"),
    ({"measured_bottleneck": {"source": "nsys", "evidence_path": "x", "metric": "m", "share_of_step_time": 1.5}}, "share_of_step_time"),
    ({"measured_bottleneck": {"source": "nsys", "evidence_path": None, "metric": "m", "share_of_step_time": 0.2}}, "evidence_path"),
    ({"measured_bottleneck": {"source": "nsys", "evidence_path": "results/none.json", "metric": "m", "share_of_step_time": 0.2}}, "does not exist"),
    ({"changes": ["precision", "kernel"], "axis": "kernel"}, "one axis per candidate"),
    ({"changes": ["precision", "compiler", "kernel"], "axis": "precision"}, "one axis per candidate"),
    ({"axis": "precision", "changes": ["kernel"]}, "declared axis"),
    ({"axis": "vibes"}, "axis must be"),
    ({"expected_speedup": 0.9}, "expected_speedup"), ({"p_promote": 1.2}, "p_promote"), ({"validation_gpu_hours": 0}, "validation_gpu_hours"),
    ({"mechanism": ""}, "missing field: mechanism"), ({"promotion_criteria": None}, "missing field: promotion_criteria"),
])
def test_refusals(bad, why):
    res = ro.rank([item(**bad)], root=REPO)
    assert res["ranked"] == [] and any(why in r for r in res["refused"][0]["reasons"]), res["refused"]


def test_refused_items_never_appear_in_the_ranking_and_do_not_hide_valid_ones():
    res = ro.rank([item(id="ok"), item(id="static", measured_bottleneck={"source": "sass", "evidence_path": "x", "metric": "m", "share_of_step_time": 0.9})], root=REPO)
    assert [r["id"] for r in res["ranked"]] == ["ok"] and res["refused"][0]["id"] == "static"


def test_template_is_refused_until_filled_and_cli(tmp_path):
    assert ro.problems(ro.template()), "an empty template must not rank"
    p = tmp_path / "items.json"
    p.write_text(json.dumps([item(), item(id="bad", axis="vibes")]))
    out = subprocess.run([sys.executable, str(REPO / "tools/wildfire/rank_optimizations.py"), str(p), "--root", str(REPO), "--json"], capture_output=True, text=True)
    assert out.returncode == 1 and json.loads(out.stdout)["ranked"][0]["id"] == "x"
    t = subprocess.run([sys.executable, str(REPO / "tools/wildfire/rank_optimizations.py"), "--template"], capture_output=True, text=True)
    assert set(json.loads(t.stdout)) >= set(ro.FIELDS)
