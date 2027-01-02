"""NVFP4 attention-decode arithmetic model: the default-off guarantee and the candidate flags (CPU only).

Every number here is CPU float64/float32/float16 arithmetic on the `nvfp4_attention` fixture. No GPU is touched and no
kernel is measured: what is asserted is that `tools/starfire/nvfp4_decode.nvfp4_attention` with its default `AttnModel()`
reproduces an independently written float64 attention, and that each candidate flag moves the output by an amount
consistent with the rounding step it names.
"""
import numpy as np
import pytest

from tools.starfire import nvfp4_decode as nf
from tools.starfire import oracle

FLAG_NAMES = ("q16", "p16", "l_from_rounded", "q_hi_lo", "p_hi_lo")


# ------------------------------------------------------------------ an independent float64 attention (no shared code)
def _reference_attention(q, k, v, scale):
    """softmax(q.k^T * scale) @ v, written as explicit triple loops. Deliberately not a second implementation of the
    module under test: no BLAS, no vectorisation, no online softmax, so agreement means something."""
    q, k, v = oracle.f64(q), oracle.f64(k), oracle.f64(v)
    scores = np.zeros((q.shape[0], k.shape[0]), np.float64)
    for i in range(q.shape[0]):
        for j in range(k.shape[0]):
            acc = 0.0
            for t in range(q.shape[1]):
                acc += float(q[i, t]) * float(k[j, t])
            scores[i, j] = acc
    probs = np.zeros((q.shape[0], k.shape[0]), np.float64)
    out = np.zeros((q.shape[0], v.shape[1]), np.float64)
    for i in range(q.shape[0]):
        s = scores[i] * scale
        e = np.exp(s - float(np.max(s)))
        p = e / float(e.sum())
        probs[i] = p
        for t in range(v.shape[1]):
            acc = 0.0
            for j in range(v.shape[0]):
                acc += float(p[j]) * float(v[j, t])
            out[i, t] = acc
    return {"scores": scores, "p": probs, "out": out, "l": probs.sum(axis=-1)}


# ------------------------------------------------------------------ the default model is the unfixed path
def test_default_model_has_no_flags_on():
    """`AttnModel()` is the unfixed path: every candidate flag off, four accumulators, and `name` says "none"."""
    m = nf.AttnModel()
    for flag in FLAG_NAMES:
        assert getattr(m, flag) is False, f"{flag} must default to off"
    assert m.accumulators == 4
    assert m.name == "none"


def test_default_attention_equals_the_float64_definition(attn):
    """With every flag off the model is bit-comparable to the definition: rel L2 under 1e-12 on out, scores and p."""
    q, k, v = attn["q"], attn["k"], attn["v"]
    ref = _reference_attention(q, k, v, nf.SCORE_SCALE)
    got = nf.nvfp4_attention(q, k, v, nf.AttnModel(), scale=nf.SCORE_SCALE, round_to="none")
    assert got["out"].shape == ref["out"].shape
    assert got["scores"].shape == ref["scores"].shape
    assert got["p"].shape == ref["p"].shape
    assert got["l"].shape == (q.shape[0],)
    assert oracle.rel_l2(ref["out"], got["out"]) < 1e-12
    assert oracle.rel_l2(ref["scores"], got["scores"]) < 1e-12
    assert oracle.rel_l2(ref["p"], got["p"]) < 1e-12
    assert got["model"] == "none"


def test_default_attention_shapes_and_probability_invariants(attn):
    """p is a probability matrix: one row per query row, rows summing to 1, and `l` is exactly the row sum."""
    q, k, v = attn["q"], attn["k"], attn["v"]
    got = nf.nvfp4_attention(q, k, v, nf.AttnModel(), scale=nf.SCORE_SCALE, round_to="none")
    assert got["p"].shape == (q.shape[0], k.shape[0])
    assert got["out"].shape == (q.shape[0], v.shape[1])
    row_sums = got["p"].sum(axis=-1)
    assert np.allclose(row_sums, 1.0, rtol=0, atol=1e-14)
    assert np.allclose(got["l"], row_sums, rtol=0, atol=1e-14)
    assert (got["p"] >= 0).all() and np.isfinite(got["p"]).all()
    # the softmax scale is applied before the max subtraction, so a score of 0 maps to exp(0) and not to 1
    assert nf.SCORE_SCALE == pytest.approx(1.0 / 16.0)


def test_duplicate_key_rows_give_identical_scores_and_probabilities(attn):
    """k[6] == k[5] bit for bit in the fixture, so their scores are identical and their softmax weights are equal.

    The value rows are *different* (only k is duplicated), so the correct statement is about the weights p[:, 5] and
    p[:, 6], not about `p * v` for the two rows - which would differ by v[5] != v[6].
    """
    q, k, v = attn["q"], attn["k"], attn["v"]
    assert np.array_equal(k[5], k[6]), "the fixture must carry an exact duplicate key row"
    assert not np.array_equal(v[5], v[6]), "the fixture duplicates the key row only; the value rows differ"
    got = nf.nvfp4_attention(q, k, v, nf.AttnModel(), scale=nf.SCORE_SCALE, round_to="none")
    assert got["scores"][:, 5] == pytest.approx(got["scores"][:, 6], rel=0, abs=0)
    assert got["p"][:, 5] == pytest.approx(got["p"][:, 6], rel=0, abs=0)
    # the duplicate pair therefore carries exactly twice one row's weight
    assert np.allclose(got["p"][:, 5] + got["p"][:, 6], 2.0 * got["p"][:, 5], rtol=0, atol=0)
    # and the two weighted value rows differ by exactly the value-row difference times that shared weight. The weight
    # is a *column* of p (one scalar per query row) and the value rows are rows of v, so the weight is broadcast along
    # the value axis: w[:, None] * v[j].
    w = got["p"][:, 5]
    assert not np.allclose(w[:, None] * v[5], w[:, None] * v[6], rtol=0, atol=0)   # the value rows differ
    assert np.allclose(w[:, None] * v[5] - w[:, None] * v[6], w[:, None] * (v[5] - v[6]), rtol=0, atol=1e-15)
    # Removing a *row* of the problem is not the same as removing that row's weight from the output: the surviving
    # rows are renormalised over 63 instead of 64 keys, so every other weight grows. The exact statement is instead
    # the one the softmax already gives: `out` is the p-weighted sum of v, so splitting the pair apart and re-summing
    # the rest must reproduce `out` to float64 precision.
    keep = np.array([j for j in range(k.shape[0]) if j not in (5, 6)])
    out_pair = (w[:, None] * v[5] + got["p"][:, 6][:, None] * v[6])
    out_rest = got["p"][:, keep] @ v[keep]
    assert np.allclose(got["out"], out_pair + out_rest, rtol=1e-12, atol=1e-14)
    # and since the two weights are bit-identical, the pair's contribution is 2*w*v[5] plus w*(v[6]-v[5])
    assert np.allclose(out_pair, 2.0 * w[:, None] * v[5] + w[:, None] * (v[6] - v[5]), rtol=1e-12, atol=1e-15)
    # Dropping the pair renormalises the row, so the surviving weights are NOT a constant multiple of the original
    # ones: the softmax denominator changes by exactly the pair's mass, so each surviving weight is rescaled by
    # 1 / (1 - w5 - w6) - the same factor for every key, but not 64/62.
    out_drop = nf.nvfp4_attention(q, np.delete(np.delete(k, 6, axis=0), 5, axis=0),
                                  np.delete(np.delete(v, 6, axis=0), 5, axis=0), nf.AttnModel(),
                                  scale=nf.SCORE_SCALE, round_to="none")
    denom = 1.0 - got["p"][:, 5] - got["p"][:, 6]
    assert np.allclose(out_drop["p"], got["p"][:, keep] / denom[:, None], rtol=1e-12, atol=1e-14)
    assert np.allclose(out_drop["out"], (got["p"][:, keep] @ v[keep]) / denom[:, None], rtol=1e-12, atol=1e-14)


def test_q_is_the_operand_that_is_rounded(attn):
    """Rounding q to fp16 changes the scores and therefore the output; rounding nothing does not."""
    q, k, v = attn["q"], attn["k"], attn["v"]
    base = nf.nvfp4_attention(q, k, v, nf.AttnModel(), scale=nf.SCORE_SCALE, round_to="none")
    with_q16 = nf.nvfp4_attention(q, k, v, nf.AttnModel(q16=True), scale=nf.SCORE_SCALE, round_to="none")
    # fp16 has 11 significant bits, so a single rounding of q moves the output by ~2^-11 relative, not by 1e-16
    assert oracle.rel_l2(base["out"], with_q16["out"]) > 1e-6
    # and the hi+lo candidate must be no worse than the single rounding it replaces
    hi_lo = nf.nvfp4_attention(q, k, v, nf.AttnModel(q_hi_lo=True), scale=nf.SCORE_SCALE, round_to="none")
    assert oracle.rel_l2(base["out"], hi_lo["out"]) <= oracle.rel_l2(base["out"], with_q16["out"])


def test_p_rounding_is_attributable_separately(attn):
    """Rounding P to fp16 moves the output on its own; `l_from_rounded` only does something once P is rounded.

    Measured on the fixture (`nvfp4_attention`, 3 query rows x 64 keys, D = 256):
      * `p16` alone moves the output by rel L2 ~1.64e-4 - the fp16 rounding of P.
      * `l_from_rounded` alone is a *no-op* here: with p unrounded, `pv` is `p` itself, so the "rounded" row sum is
        bit-identical to the unrounded one. That is arithmetic, not a defect in the flag.
      * `p16` + `l_from_rounded` differs from `p16` alone only through the normaliser: rel L2 ~3.5e-6, which is the
        fp16 rounding of the row sums (measured drift in `l` is 5.7e-6 and 2.9e-6 on rows 0 and 2, and exactly 0 on
        row 1, where the fp16 row sum happens to be 1.0). That is ~50x below the rounding of P itself and inside the
        fp16 budget, so the two effects are separable but not negligible.
    """
    q, k, v = attn["q"], attn["k"], attn["v"]
    base = nf.nvfp4_attention(q, k, v, nf.AttnModel(), scale=nf.SCORE_SCALE, round_to="none")
    p16 = nf.nvfp4_attention(q, k, v, nf.AttnModel(p16=True), scale=nf.SCORE_SCALE, round_to="none")
    l_rounded = nf.nvfp4_attention(q, k, v, nf.AttnModel(l_from_rounded=True), scale=nf.SCORE_SCALE, round_to="none")
    both = nf.nvfp4_attention(q, k, v, nf.AttnModel(p16=True, l_from_rounded=True), scale=nf.SCORE_SCALE,
                              round_to="none")
    # with p16 only, `l` is still the unrounded row sum, so the normaliser is unchanged
    assert np.array_equal(p16["l"], base["l"])
    # with l_from_rounded only and p unrounded, `l` is the rounded row sum of the unrounded probabilities: identical
    assert np.array_equal(l_rounded["l"], base["l"])
    assert oracle.rel_l2(base["out"], l_rounded["out"]) == 0.0
    # the normaliser moves only when both are on
    assert not np.array_equal(both["l"], p16["l"])
    assert not np.array_equal(both["l"], np.ones(3))
    # and that normaliser shift is small next to the rounding of P itself
    r_p16 = oracle.rel_l2(base["out"], p16["out"])
    r_both = oracle.rel_l2(base["out"], both["out"])
    r_norm = oracle.rel_l2(p16["out"], both["out"])
    assert r_p16 > 1e-6, r_p16
    assert r_both > r_p16 - 1e-9
    assert r_norm > 0.0 and r_norm < r_p16 / 10.0, (r_norm, r_p16)
    # every flag stays inside the fp16 budget the engine-side reports attribute to one rounding step
    for got in (p16, l_rounded, both):
        assert oracle.rel_l2(base["out"], got["out"]) < 5e-3
    # and the names the model reports name the flags, not the accumulator count
    assert nf.AttnModel(p16=True, l_from_rounded=True).name == "p16,l_from_rounded"
    assert both["model"] == "p16,l_from_rounded"


def test_accumulator_count_is_an_order_property_not_a_value_change():
    """N accumulators stripe the reduction axis and are added pairwise; the score must not change with the count."""
    rng = np.random.default_rng(4304)
    q, k = rng.normal(size=(2, 64)), rng.normal(size=(64, 64))
    ref = np.array([[float(np.dot(q[i], k[j])) for j in range(64)] for i in range(2)], np.float64)
    worst = 0.0
    for n_acc in range(1, 9):
        got = nf.nvfp4_attention(q, k, np.zeros((64, 64)), nf.AttnModel(accumulators=n_acc), scale=1.0,
                                 round_to="none")
        worst = max(worst, oracle.rel_l2(ref, got["scores"]))
    assert worst < 1e-12, f"the accumulator order moved the score by {worst}"


def test_attention_rejects_mismatched_widths():
    q = np.zeros((2, 8))
    with pytest.raises(ValueError):
        nf.nvfp4_attention(q, np.zeros((4, 16)), np.zeros((4, 16)))


# ------------------------------------------------------------------ the un-rotate step
def test_fwht256_round_trip_is_the_identity():
    """The engine's fwht256 is unnormalised (H H = 256 I), so forward after inverse is the identity."""
    x = np.random.default_rng(4304).normal(size=(3, 256))
    assert oracle.rel_l2(x, nf.fwht256_forward(nf.fwht256_inverse(x))) < 1e-12


def test_fwht256_delta_transform_is_pm_over_256():
    """The transform of a unit impulse is the +-1 Walsh row (column 7 of H) scaled by 1/256.

    The sign pattern is H[:, 7], not a single +1 at index 7: for the Sylvester construction H[i, 7] = (-1)^popcount(i),
    so H[7, 7] = (-1)^3 = -1 and the impulse response's 8th entry is -1/256.
    """
    delta = np.zeros((1, 256))
    delta[0, 7] = 1.0
    t = nf.fwht256_inverse(delta)[0]
    # every entry is +-1/256: the transform of a delta is a +-1 pattern scaled by 1/256
    assert np.all(np.abs(np.abs(t * 256.0) - 1.0) < 1e-12)
    h = np.ones((1, 1))
    while h.shape[0] < 256:
        h = np.block([[h, h], [h, -h]])
    assert np.array_equal(t * 256.0, h[:, 7])
    assert t[7] == pytest.approx(-1.0 / 256.0)
    # and a delta at index 0 (all-ones Walsh row) is the uniform +-1/256 pattern
    d0 = np.zeros((1, 256))
    d0[0, 0] = 1.0
    assert np.allclose(nf.fwht256_inverse(d0)[0], 1.0 / 256.0)


def test_fwht256_is_symmetric_and_orthogonal_up_to_scale():
    h = np.ones((1, 1))
    while h.shape[0] < 256:
        h = np.block([[h, h], [h, -h]])
    assert np.array_equal(h, h.T)
    assert np.allclose(h @ h, 256.0 * np.eye(256), atol=1e-12)
    x = np.random.default_rng(99).normal(size=(2, 256))
    # ||x H||^2 = 256 ||x||^2 for the unnormalised transform: the squared norm, not the sum of the entries
    assert np.allclose(((x @ h) ** 2).sum(axis=-1), 256.0 * (x * x).sum(axis=-1), rtol=1e-12)
    # `fwht256_inverse` divides by 256, so it scales the norm by 1/256: ||x H / 256||^2 = ||x||^2 / 256
    y = nf.fwht256_inverse(x)
    assert np.allclose(((y) ** 2).sum(axis=-1), (x * x).sum(axis=-1) / 256.0, rtol=1e-12)
    # and `fwht256_forward` agrees with the explicit matrix product it is defined as
    assert np.array_equal(nf.fwht256_forward(x), x @ h)
    assert np.array_equal(nf.fwht256_inverse(x), (x @ h) / 256.0)