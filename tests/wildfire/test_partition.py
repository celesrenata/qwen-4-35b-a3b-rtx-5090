"""Window partition: smallest number of consecutive windows under a cap; a plan that cannot fit is flagged, never hidden."""
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "wildfire"))
import partition as pt  # noqa: E402

OVER = pt.Budgets().overhead_s


def test_overhead_is_the_sum_of_the_window_budgets():
    assert OVER == 60 + 60 + 30 + 180
    assert pt.DEFAULT_CAP_S == 1580 and pt.MAX_WINDOW_S == 7200


def test_plan_estimate_counts_every_step_at_its_timeout():
    assert pt.plan_estimate_s([60, 420, 420, 420]) == 1320 + pt.FREEZE_S + pt.PLAN_RELEASE_S
    with pytest.raises(ValueError):
        pt.plan_estimate_s([0])


def test_everything_fits_one_window_when_the_cap_allows():
    w = pt.partition([("a", 400), ("b", 300), ("c", 200)], cap_s=OVER + 900)
    assert len(w) == 1 and w[0].plans == ["a", "b", "c"] and w[0].total_s == OVER + 900 and not w[0].exceeds_cap


def test_order_is_preserved_and_windows_are_the_fewest_consecutive_groups():
    est = [("a", 500), ("b", 500), ("c", 500), ("d", 500), ("e", 100)]
    w = pt.partition(est, cap_s=OVER + 1000)
    assert [x.plans for x in w] == [["a", "b"], ["c", "d"], ["e"]]
    assert [p for x in w for p in x.plans] == [p for p, _ in est]
    # brute force over all consecutive groupings: nothing fits in fewer windows
    best = min(len(g) for g in _groupings(est, OVER + 1000))
    assert len(w) == best


def _groupings(est, cap):
    if not est:
        yield []
        return
    tot = OVER
    for i in range(1, len(est) + 1):
        tot += est[i - 1][1]
        if tot > cap:
            break
        for rest in _groupings(est[i:], cap):
            yield [est[:i]] + rest


def test_oversize_plan_gets_its_own_flagged_window():
    w = pt.partition([("a", 400), ("big", 5000), ("c", 400)], cap_s=pt.DEFAULT_CAP_S)
    assert [x.plans for x in w] == [["a"], ["big"], ["c"]]
    assert [x.exceeds_cap for x in w] == [False, True, False]
    assert w[1].to_dict()["required_cap_s"] == 5000 + OVER and w[0].to_dict()["required_cap_s"] is None


def test_max_window_is_reported():
    w = pt.partition([("x", 7200)], cap_s=pt.DEFAULT_CAP_S)
    assert w[0].exceeds_max_window


def test_cap_below_overhead_and_bad_input_are_refused():
    with pytest.raises(ValueError):
        pt.partition([("a", 10)], cap_s=OVER)
    with pytest.raises(ValueError):
        pt.partition([("a", 0)])
    with pytest.raises(ValueError):
        pt.partition([("a", 10), ("a", 10)])


def test_larger_cap_never_needs_more_windows():
    est = [(f"p{i}", 300 + 137 * i) for i in range(12)]
    counts = [len(pt.partition(est, c)) for c in (OVER + 400, OVER + 900, OVER + 1500, OVER + 3000, OVER + 9000)]
    assert counts == sorted(counts, reverse=True)


def test_split_steps_groups_by_limit_and_keeps_order():
    steps = [("a", 400), ("b", 400), ("c", 400), ("d", 400), ("e", 1000)]
    groups = pt.split_steps(steps, max_plan_s=pt.FREEZE_S + pt.PLAN_RELEASE_S + 900)
    assert groups == [["a", "b"], ["c", "d"], ["e"]]
    assert [s for g in groups for s in g] == [s for s, _ in steps]
