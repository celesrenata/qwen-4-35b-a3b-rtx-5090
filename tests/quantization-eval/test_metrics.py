"""CPU-only tests for foxfire_eval.metrics (Task 12.1; Req 12.1, 12.2, 12.7, 12.8)."""
import math

import numpy as np
import pytest

from foxfire_eval import metrics as m

DET = m.deterministic_profile()
REC = m.recommended_profile(0.5)


def test_layer_output_error_known():
    r = m.layer_output_error(np.array([3.0, 4.0]), np.array([3.0, 4.0 + 0.5]))
    assert r["rel_l2"] == pytest.approx(0.5 / 5.0)
    assert r["max_abs"] == pytest.approx(0.5)
    assert r["mse"] == pytest.approx(0.125)
    z = m.layer_output_error(np.zeros(3), np.zeros(3))
    assert z["rel_l2"] == 0.0
    assert m.layer_output_error(np.zeros(2), np.ones(2))["rel_l2"] == math.inf


def test_shape_mismatch_raises():
    with pytest.raises(ValueError):
        m.layer_output_error(np.zeros(2), np.zeros(3))


def test_kld_known_value():
    # ref = softmax([0,0]) = [.5,.5]; cand logits [ln 3, 0] -> [.75,.25]
    ref = np.array([[0.0, 0.0]])
    cand = np.array([[math.log(3.0), 0.0]])
    expected = 0.5 * math.log(0.5 / 0.75) + 0.5 * math.log(0.5 / 0.25)
    assert m.logit_kld(ref, cand, DET) == pytest.approx(expected)
    assert m.logit_kld(ref, cand, DET) > 0


def test_kld_depends_on_profile_temperature():
    ref = np.array([[0.0, 2.0, 1.0]])
    cand = np.array([[0.5, 1.0, 1.5]])
    assert m.logit_kld(ref, cand, DET) != pytest.approx(m.logit_kld(ref, cand, REC))


def test_topk_agreement_known():
    ref = np.array([[5.0, 4.0, 1.0, 0.0], [0.0, 1.0, 2.0, 3.0]])
    cand = np.array([[5.0, 1.0, 4.0, 0.0], [3.0, 2.0, 1.0, 0.0]])
    assert m.topk_agreement(ref, cand, 1) == pytest.approx(0.5)  # row0 agrees, row1 not
    assert m.topk_agreement(ref, cand, 2) == pytest.approx((0.5 + 0.0) / 2)
    with pytest.raises(ValueError):
        m.topk_agreement(ref, cand, 9)


def test_routing_and_indexer_change():
    ref = np.array([[0, 1], [2, 3]])
    cand = np.array([[1, 0], [2, 9]])  # row0 same set, row1 half changed
    assert m.routing_change_rate(ref, cand) == pytest.approx(0.25)
    assert m.indexer_selection_change_rate(ref, ref) == 0.0
    assert m.indexer_selection_change_rate(ref, ref + 100) == 1.0


def test_mtp_acceptance_profiles():
    tgt = np.array([[3.0, 0.0], [0.0, 3.0]])
    drf = np.array([[3.0, 0.0], [3.0, 0.0]])
    assert m.mtp_acceptance(tgt, drf, DET) == pytest.approx(0.5)
    # identical distributions accept with probability 1 under sampling
    assert m.mtp_acceptance(tgt, tgt, REC) == pytest.approx(1.0)
    # disjoint-ish: expected acceptance = sum min(p,q)
    a = m.mtp_acceptance(np.array([[0.0, 0.0]]), np.array([[math.log(3.0), 0.0]]), DET.__class__("recommended", 1.0))
    assert a == pytest.approx(0.5 + 0.25)


def test_profile_validation_and_per_profile_report():
    with pytest.raises(ValueError):
        m.SamplingProfile("bogus")
    with pytest.raises(ValueError):
        m.recommended_profile(0.0)
    ref = np.random.default_rng(0).normal(size=(4, 8))
    rep = m.evaluate_all_profiles({"deterministic": DET, "recommended": REC}, ref, ref + 0.1)
    assert set(rep) == {"deterministic", "recommended"}
    assert {"logit_kld", "top1_agreement", "top5_agreement"} <= set(rep["deterministic"])


@pytest.mark.parametrize("profile", [DET, REC, m.recommended_profile(1.3)])
def test_self_divergence_is_zero_property(profile):
    """Req 12.8: KLD of any logit set against itself is exactly zero (over many random sets)."""
    rng = np.random.default_rng(1234)
    for _ in range(200):
        shape = (int(rng.integers(1, 6)), int(rng.integers(2, 40)))
        logits = rng.normal(scale=float(rng.choice([0.1, 1, 10, 50])), size=shape)
        assert m.logit_kld(logits, logits, profile) == 0.0
        assert m.topk_agreement(logits, logits, 1) == 1.0
