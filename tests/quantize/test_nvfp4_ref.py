"""Known-answer and property tests for the CPU NVFP4 reference (tools/quantize/nvfp4_ref.py).

Oracles that do not share code with the implementation: hand-derived vectors, `ml_dtypes` casts (E2M1, E4M3FN),
and a literal NumPy transcription of ModelOpt v0.48.0 `NVFP4QTensor._cast_fp4` / `get_weights_scaling_factor`.
"""
import numpy as np
import pytest
from hypothesis import assume, given, settings, strategies as st
from hypothesis.extra import numpy as hnp
import ml_dtypes

from foxfire_quantize import nvfp4_ref as nf


# ---------------------------------------------------------------- tables vs ml_dtypes
def test_e2m1_table_matches_ml_dtypes():
    # ml_dtypes stores one 4-bit value per byte
    vals = np.arange(16, dtype=np.uint8).view(ml_dtypes.float4_e2m1fn).astype(np.float64)
    np.testing.assert_array_equal(vals, nf.E2M1)


def test_e4m3_table_matches_ml_dtypes():
    vals = np.arange(256, dtype=np.uint8).view(ml_dtypes.float8_e4m3fn).astype(np.float64)
    np.testing.assert_array_equal(np.isnan(vals), np.isnan(nf.E4M3))
    m = ~np.isnan(vals)
    np.testing.assert_array_equal(vals[m], nf.E4M3[m])


@given(hnp.arrays(np.float32, st.integers(1, 200),
                  elements=st.floats(2.0 ** -9, 448, width=32)))
def test_e4m3_encode_matches_ml_dtypes(x):
    ours = nf.e4m3_encode(x)
    ref = x.astype(ml_dtypes.float8_e4m3fn).view(np.uint8)
    np.testing.assert_array_equal(ours, ref)


@given(hnp.arrays(np.float32, st.integers(1, 200), elements=st.floats(0, 8, width=32)))
def test_e2m1_encode_matches_ml_dtypes(x):
    ours = nf.e2m1_encode_magnitude(x)
    ref = (x.astype(ml_dtypes.float4_e2m1fn)).view(np.uint8) & 7
    np.testing.assert_array_equal(ours, ref)


# ---------------------------------------------------------------- tie behavior and saturation (hand-derived)
@pytest.mark.parametrize("x,code", [
    (0.0, 0), (0.25, 0), (0.2500001, 1), (0.5, 1), (0.75, 2), (1.0, 2), (1.25, 2), (1.2500001, 3),
    (1.75, 4), (2.5, 4), (2.5000001, 5), (3.5, 6), (5.0, 6), (5.0000001, 7), (6.0, 7), (1e9, 7)])
def test_e2m1_rounding_known_answers(x, code):
    assert int(nf.e2m1_encode_magnitude(np.float64(x))) == code


def _modelopt_cast_fp4(w):
    """Literal transcription of ModelOpt 0.48.0 NVFP4QTensor._cast_fp4 (torch.searchsorted side='left')."""
    bounds = np.array([0.25, 0.75, 1.25, 1.75, 2.5, 3.5, 5], np.float32)
    sign = (w < 0).astype(np.uint8)
    a = np.abs(w)
    o = np.searchsorted(bounds, a, side="left").astype(np.uint8)
    odd = np.isin(a, bounds[[1, 3, 5]]).astype(np.uint8)
    return (sign << 3) + o + odd


def _modelopt_quantize(w):
    w = w.astype(np.float32)
    s2 = np.float32(np.abs(w).max()) / np.float32(6 * 448)
    bam = np.abs(w.reshape(w.shape[0], -1, 16)).max(-1)
    sc = bam / (np.float32(6) * s2)
    sc[sc == 0] = 1.0
    sc8 = np.clip(sc, 2.0 ** -9, 448).astype(ml_dtypes.float8_e4m3fn)
    div = sc8.astype(np.float32) * s2
    scaled = (w.reshape(w.shape[0], -1, 16) / div[..., None]).reshape(w.shape)
    q = _modelopt_cast_fp4(scaled)
    return (q[:, 1::2] << 4) | q[:, 0::2], sc8.view(np.uint8), s2


@pytest.mark.parametrize("seed", range(8))
def test_matches_modelopt_transcription_on_random_matrices(seed):
    rng = np.random.default_rng(seed)
    w = (rng.standard_normal((24, 128)) * rng.choice([1e-3, 1, 30])).astype(np.float32)
    w[:, :16] *= rng.choice([1, 100])                 # heterogeneous block ranges
    t = nf.quantize(w)
    c, s, s2 = _modelopt_quantize(w)
    np.testing.assert_array_equal(t.codes, c)
    np.testing.assert_array_equal(t.scales, s)
    assert t.scale2 == s2


def test_exact_tie_inputs_agree_with_modelopt():
    # amax 6 -> s2 = 6/2688; block scale 1.0-ish; craft a block that scales onto the tie points exactly
    ties = np.array([0.25, 0.75, 1.25, 1.75, 2.5, 3.5, 5.0, 6.0, -0.75, -1.75, -3.5, 0.0, 0.5, 1, 2, 3], np.float32)
    w = ties.reshape(1, 16)
    t = nf.quantize(w)
    c, s, s2 = _modelopt_quantize(w)
    np.testing.assert_array_equal(t.codes, c)
    np.testing.assert_array_equal(unp := nf.unpack_codes(t.codes) & 7,
                                  (nf.unpack_codes(c) & 7))
    assert unp.shape == (1, 16)


# ---------------------------------------------------------------- layout: nibble order, hand-built tensor
def test_nibble_order_low_nibble_is_even_element():
    w = np.zeros((1, 16), np.float32)
    w[0, 0], w[0, 1] = 6.0, -6.0           # amax 6 -> block scale 1 once s2 is applied
    t = nf.quantize(w)
    assert t.codes[0, 0] == (0b1111 << 4) | 0b0111      # element 1 (-6) high nibble, element 0 (+6) low nibble
    d = nf.dequantize(t)
    np.testing.assert_allclose(d[0, :2], [6.0, -6.0], rtol=1e-6)


def test_known_decode_hand_built():
    packed = np.array([[0x21, 0x43, 0x65, 0x87, 0, 0, 0, 0]], np.uint8)      # codes 1..8 then zeros
    scale = np.array([[nf.e4m3_encode(np.array([2.0]))[0]]], np.uint8)       # block scale 2.0, s2 0.5 -> factor 1
    out = nf.dequantize_arrays(packed, scale, np.float32(0.5))
    np.testing.assert_array_equal(out[0, :8], np.array([0.5, 1, 1.5, 2, 3, 4, 6, -0.0], np.float32))
    assert np.signbit(out[0, 7])


# ---------------------------------------------------------------- edge cases
def test_all_zero_tensor_is_stable():
    t = nf.quantize(np.zeros((4, 32), np.float32))
    assert (t.codes == 0).all() and nf.E4M3[t.scales].tolist() == [[1.0, 1.0]] * 4 and t.scale2 == 1
    assert not nf.dequantize(t).any()


def test_zero_block_inside_nonzero_tensor():
    w = np.zeros((1, 32), np.float32)
    w[0, 16:] = np.linspace(-3, 3, 16)
    t = nf.quantize(w)
    assert nf.E4M3[t.scales[0, 0]] == 1.0 and not nf.dequantize(t)[0, :16].any()
    assert t.stats["zero_block_fraction"] == 0.5


def test_nonfinite_raises_by_default_and_zero_policy_counts():
    w = np.ones((1, 16), np.float32)
    w[0, 3] = np.nan
    w[0, 4] = np.inf
    with pytest.raises(nf.NonFiniteInputError):
        nf.quantize(w)
    t = nf.quantize(w, nonfinite="zero")
    assert t.stats["nonfinite_replaced"] == 2 and np.isfinite(nf.dequantize(t)).all()


def test_padding_to_block_multiple():
    w = np.random.default_rng(0).standard_normal((3, 20)).astype(np.float32)
    t = nf.quantize(w)
    assert t.codes.shape == (3, 16) and t.scales.shape == (3, 2) and t.stats["padded_cols"] == 12
    assert nf.dequantize(t).shape == (3, 20)


def test_scale_underflow_clamps_to_min_subnormal():
    w = np.zeros((1, 32), np.float32)
    w[0, 0] = 448 * 6 * 1.0          # sets amax
    w[0, 16] = 1e-7                  # block whose scale underflows below 2**-9
    t = nf.quantize(w)
    assert nf.E4M3[t.scales[0, 1]] == 2.0 ** -9 and t.stats["scale_clamped_low_fraction"] > 0


def test_scale_overflow_clamps_with_explicit_small_s2():
    w = np.full((1, 16), 1000.0, np.float32)
    t = nf.quantize(w, scale2=1e-3)           # forces block_amax/(6*s2) >> 448
    assert nf.E4M3[t.scales[0, 0]] == 448.0 and t.stats["scale_clamped_high_fraction"] == 1.0
    assert t.stats["saturation_fraction"] == 1.0


def test_negative_value_rounding_to_zero_is_negative_zero():
    w = np.zeros((1, 16), np.float32)
    w[0, 0] = 6.0
    w[0, 1] = -1e-9
    t = nf.quantize(w)
    assert nf.unpack_codes(t.codes)[0, 1] == 8
    assert np.signbit(nf.dequantize(t)[0, 1])


def test_nan_scale_code_rejected_on_decode():
    with pytest.raises(ValueError):
        nf.dequantize_arrays(np.zeros((1, 8), np.uint8), np.array([[0x7F]], np.uint8), 1.0)


# ---------------------------------------------------------------- properties
mats = hnp.arrays(np.float32, st.tuples(st.integers(1, 6), st.sampled_from([16, 32, 48])),
                  elements=st.floats(-1e4, 1e4, width=32))


@settings(max_examples=150, deadline=None)
@given(mats)
def test_decode_is_a_fixed_point_of_quantize(w):
    """Requantizing decoded values with the same s2 and scales reproduces the codes (idempotence)."""
    t = nf.quantize(w)
    # Domain: every block scale is a normal E4M3 value (code >= 8). In the subnormal range the scale grid is so coarse
    # (spacing 2**-9) that the block maximum can decode to code 4 instead of 6; the re-derived scale then differs. A
    # measured 782 of 17,356 subnormal-scale cases fail and 0 of 42,644 normal-scale cases (tests/ history, FOXFIRE).
    assume(bool((t.scales >= 8).all()))
    d = nf.dequantize(t)
    t2 = nf.quantize(d, scale2=float(t.scale2))
    np.testing.assert_array_equal(nf.dequantize(t2), d)


@settings(max_examples=150, deadline=None)
@given(mats)
def test_error_bounds_and_shapes(w):
    t = nf.quantize(w)
    d = nf.dequantize(t)
    assert d.shape == w.shape and np.isfinite(d).all()
    sc = nf.E4M3[t.scales].astype(np.float64) * float(t.scale2)
    bound = np.repeat(sc, 16, axis=1)[:, : w.shape[1]] * 1.0 + 1e-30      # grid step is at most 2 * scale
    # absolute error is at most one grid step (2*scale) unless the block saturates
    assert (np.abs(d - w) <= 2.0 * bound + np.abs(w) * 1e-6).all() or t.stats["saturation_fraction"] > 0 \
        or t.stats["scale_clamped_low_fraction"] > 0


@settings(max_examples=100, deadline=None)
@given(mats)
def test_scale_equivariance_by_power_of_two(w):
    """Exact for every tensor whose global scale stays a normal float32. Below that (amax < 2688 * 2**-126, about
    3.2e-35) s2 = amax / 2688 is subnormal or flushes to zero, so scaling by 4 changes its rounding: the property is
    invalid there, not the quantizer (see the two boundary tests below)."""
    amax = float(np.abs(w).max())
    assume(amax == 0.0 or amax >= 1e-30)
    t1 = nf.quantize(w)
    t2 = nf.quantize(w * np.float32(4.0))
    np.testing.assert_array_equal(t1.codes, t2.codes)


@pytest.mark.parametrize("amax", [3.3e-35, 1e-30, 1e-10, 1.0, 1e4])
def test_scale_equivariance_holds_across_the_normal_range(amax):
    w = np.linspace(-amax, amax, 64, dtype=np.float32).reshape(2, 32)
    t1, t2 = nf.quantize(w), nf.quantize(w * np.float32(4.0))
    np.testing.assert_array_equal(t1.codes, t2.codes)
    np.testing.assert_array_equal(t1.scales, t2.scales)
def test_global_scale_underflow_regime_is_explicit():
    """Documented edge, not a defect against the reference arithmetic: a nonzero tensor whose amax / 2688 rounds to
    float32 zero gets s2 = 1 (the all-zero rule), so every value flushes to code 0. Real weights are far above it."""
    tiny = np.full((1, 16), 6.42e-43, np.float32)
    assert nf.global_scale(6.42e-43) == 0
    t = nf.quantize(tiny)
    assert t.scale2 == np.float32(1) and not t.codes.any()
    assert nf.quantize(tiny * np.float32(4.0)).scale2 != np.float32(1)       # one step up, s2 is a subnormal, not pinned
def test_error_metrics_known_values():
    r = np.array([1.0, 2.0, 3.0, 4.0])
    d = np.array([1.0, 2.0, 3.0, 5.0])
    m = nf.error_metrics(r, d)
    assert m["mse"] == pytest.approx(0.25) and m["max_abs_err"] == 1.0
    assert m["rel_l2"] == pytest.approx(1 / np.sqrt(30)) and m["cosine"] == pytest.approx(34 / np.sqrt(30 * 39))


def test_per_expert_metrics_independent_scales():
    rng = np.random.default_rng(1)
    exp = {0: rng.standard_normal((8, 32)).astype(np.float32), 1: 100 * rng.standard_normal((8, 32)).astype(np.float32)}
    pm = nf.per_expert_metrics(exp)
    assert set(pm) == {0, 1} and pm[0]["scales"]["s2"] != pm[1]["scales"]["s2"]
    assert 0.05 < pm[0]["rel_l2"] < 0.2          # NVFP4 on Gaussian data: ~10% relative L2


@settings(max_examples=100, deadline=None)
@given(mats)
def test_encode_with_scales_reproduces_decoded_codes(w):
    """Decoding then re-encoding on the same grid is exact: the check used on calibrated (non-RTN) checkpoints."""
    t = nf.quantize(w)
    d = nf.dequantize(t)
    again = nf.encode_with_scales(d, t.scales, t.scale2)
    np.testing.assert_array_equal(nf.dequantize_arrays(again, t.scales, t.scale2), d)


def test_s2_rules_differ_by_at_most_one_ulp_and_are_exposed():
    rng = np.random.default_rng(9)
    amax = np.abs(rng.standard_normal(2000)).astype(np.float32) * 7
    d = np.array([nf.global_scale(a, "div") for a in amax])
    r = np.array([nf.global_scale(a, "recip") for a in amax])
    assert (np.abs(d - r) <= np.spacing(d) * 1.01).all() and (d != r).any()
    with pytest.raises(ValueError):
        nf.global_scale(1.0, "x")
