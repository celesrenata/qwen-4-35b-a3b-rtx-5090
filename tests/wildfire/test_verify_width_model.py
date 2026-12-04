"""CPU verify-width model: identities of the geometric window model, the FL-01 fit, and that wider is not assumed faster."""
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import verify_width_model as m  # noqa: E402


def test_distribution_sums_to_one_and_mean_matches_expected_committed():
    q = [0.9, 0.8, 0.5]
    d = m.width_distribution(q)
    assert abs(sum(d) - 1.0) < 1e-12 and len(d) == 4
    assert abs(1 + sum(k * p for k, p in enumerate(d)) - m.expected_committed(q)) < 1e-12
    assert m.expected_committed([]) == 1.0 and m.expected_committed([1.0, 1.0, 1.0]) == 4.0


def test_fit_q_on_fl01_windows():
    drafter = [(2, 1)] * 24 + [(2, 0)] * 2
    assert abs(m.fit_q(drafter) - 24 / 26) < 1e-12
    assert m.fit_q([(4, 3)]) == 1.0                    # all drafts accepted: no rejection observed, the fit is the upper bound
    assert m.fit_q([(1, 0)]) is None


def test_mixture_without_lookup_is_the_drafter_alone():
    r = m.mixture(2, 0.92, 4, 0.9, 0.0, m.shape_cost)
    assert r["width_distribution"] == {2: 1.0} and abs(r["relative_to_drafter_only"] - 1.0) < 1e-12
    assert abs(r["committed_per_call"] - 1.92) < 1e-12


def test_mixture_mean_width_and_committed_are_linear_in_the_share():
    r = m.mixture(2, 0.9, 4, 0.8, 0.25, m.shape_cost)
    assert abs(r["mean_width"] - (0.75 * 2 + 0.25 * 4)) < 1e-12
    assert abs(r["committed_per_call"] - (0.75 * 1.9 + 0.25 * (1 + 0.8 + 0.64 + 0.512))) < 1e-12
    with pytest.raises(ValueError):
        m.mixture(2, 0.9, 4, 0.8, 1.5, m.shape_cost)


def test_widening_does_not_always_pay():
    cost_cheap, cost_dear = (lambda t: m.shape_cost(t, 0.05)), (lambda t: m.shape_cost(t, 0.9))
    q = [0.9, 0.9, 0.9]
    assert m.widening_pays(q, 2, cost_cheap)["pays"] is True
    assert m.widening_pays(q, 2, cost_dear)["pays"] is False
    assert m.widening_pays([0.3, 0.3, 0.3], 2, m.shape_cost)["pays"] is False


def test_breakeven_acceptance_rises_with_row_cost_and_can_be_unreachable():
    lo = m.lookup_breakeven_q(2, 0.92, 4, lambda t: m.shape_cost(t, 0.1))
    hi = m.lookup_breakeven_q(2, 0.92, 4, lambda t: m.shape_cost(t, 0.6))
    assert lo is not None and hi is not None and lo < hi
    assert m.lookup_breakeven_q(2, 0.92, 4, lambda t: m.shape_cost(t, 5.0)) is None


def test_prior_shape_matches_engine_table():
    src = (ROOT / "tools" / "wildfire" / "verify_width_model.py").read_text()
    assert "1.0, 1.35, 1.7, 2.05, 2.45" in src and m.shape_cost(4) == 2.05 and m.shape_cost(1) == 1.0


def test_cli(capsys):
    assert m.main(["--drafter-q", "0.92", "--lookup-q", "0.9", "--lookup-share", "0.2", "--cost-slope", "0.35"]) == 0
    assert '"relative_to_drafter_only"' in capsys.readouterr().out
