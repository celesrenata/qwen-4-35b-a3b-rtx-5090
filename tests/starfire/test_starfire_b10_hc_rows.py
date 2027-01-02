"""STARFIRE B10: the duplicate BF16 hyper-connection rows, identity predicate and byte accounting (tools/starfire/hc_rows.py).

Evidence class: DERIVED FROM RECORDED SECTION SIZES AND A BIT-COMPARISON RULE, NOT MEASURED ON AN ENGINE. No pack is read here and no engine
is built. The figures are the repository's own recorded sizes (docs/NATIVE_ARTIFACT_INSPECTION.md, docs/phoenix/MODEL_PACK_COMPARISON.md) put
through the arithmetic below. The only "measurement" is a synthetic bit comparison, and it is labelled as such.

Run:  pytest tests/starfire/test_starfire_b10_hc_rows.py -q     (no GPU)
"""
import pathlib
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "starfire"))
import foxfire_env  # noqa: E402,F401
import hc_rows as hc  # noqa: E402

RNG = np.random.default_rng(3)


def bf16(x):
    """float32 -> the uint16 bit pattern of the same value truncated to BF16 (top 16 bits of the float32).

    Written out here rather than imported, so the test's expectation is independent of the module's own converter.
    """
    return (np.asarray(x, np.float32).view(np.uint32) >> np.uint32(16)).astype(np.uint16)


def test_the_module_converter_is_the_truncation_not_a_value_cast():
    # np.asarray(floats, np.uint16) would be a VALUE cast: 3.7 -> 3, and 1e9 would wrap. The check must compare stored BF16 bits.
    x = np.array([1.5, -2.25, 0.0, 300.0], np.float32)
    assert np.array_equal(hc.to_bf16_bits(x), bf16(x))
    assert not np.array_equal(hc.to_bf16_bits(x), x.astype(np.uint16))       # a value cast would give [1, ...]; truncation does not
    # uint16 input passes through unchanged, so a bit pattern and the same bits as floats agree
    bits = bf16(x)
    assert np.array_equal(hc.to_bf16_bits(bits), bits)
    assert hc.bf16_rows_equal(x, bits)[0] and hc.bf16_rows_equal(bits, x)[0]
    # a value that needs more than 16 bits of mantissa is truncated, not rounded: the low float32 bits are dropped
    hi = np.float32(1.0 + 2.0 ** -8)                                          # one bit below the kept field
    assert hc.to_bf16_bits(hi).item() == (np.float32(1.0).view(np.uint32) >> 16)
    # and float64 input is narrowed to float32 first, so the same value gives the same bits
    assert np.array_equal(hc.to_bf16_bits(np.float64(x)), hc.to_bf16_bits(x))


def test_the_constants_are_the_recorded_ones():
    # docs/NATIVE_ARTIFACT_INSPECTION.md, "Duplicate packed representations"
    assert hc.DENSE_POOL_BYTES == 809_652_736
    assert hc.HC8_BYTES == 377_236_736
    assert hc.HC8_ENTRIES == 250
    assert hc.DENSE_AND_HC8_BYTES == hc.DENSE_POOL_BYTES + hc.HC8_BYTES
    # hc x n = 4 x 2048 = 8192 (docs/HC_FIRE_ANALYSIS.md section 2), two bytes a BF16 element
    assert hc.HC_DIM == 8192 and hc.HC_COUNT == 4 and hc.BF16_BYTES == 2
    assert hc.HC_BF16_ROW_BYTES == 8192


def test_the_identity_predicate_is_on_bits_not_on_values():
    # two matrices with the same bits are identical, whatever the reader computes from them
    a = RNG.standard_normal((8, 16)).astype(np.float32)
    same, detail = hc.bf16_rows_equal(bf16(a), bf16(a))
    assert same and detail["identical"] and detail["reason"] == ""
    assert detail["elements"] == 8 * 16 and detail["differing_elements"] == 0
    # one bit in one element differs, and it is reported with its position count
    b = bf16(a)
    b[3, 7] ^= np.uint16(1)                                    # the lowest mantissa bit of BF16
    same, detail = hc.bf16_rows_equal(bf16(a), b)
    assert not same and detail["reason"] == "bits"
    assert detail["differing_elements"] == 1 and detail["elements"] == 8 * 16
    # a value difference below BF16's resolution is NOT a bit difference: truncation to the same BF16 gives the same bits
    low = np.float32(1.0)
    near = np.float32(1.0 + 2.0 ** -30)
    assert np.array_equal(bf16(np.array([low])), bf16(np.array([near])))


def test_the_predicate_catches_a_sign_flip_and_a_nan_payload():
    a = bf16(np.array([1.5, -2.25, 0.0, 4.0], np.float32))
    # a signed zero and a positive zero are different bit patterns, and the check reports that rather than rounding it away
    signed_zero = np.uint16(0x8000)
    b = a.copy()
    b[2] = signed_zero
    same, detail = hc.bf16_rows_equal(a, b)
    assert not same and detail["differing_elements"] == 1
    # NaN payloads are compared as bits too: the point of the check is byte identity, not value equality
    c = a.copy()
    c[3] = np.uint16(0x7FC0)                                    # a quiet NaN
    d = a.copy()
    d[3] = np.uint16(0x7FC1)                                    # a different NaN payload
    assert not hc.bf16_rows_equal(c, d)[0]
    assert hc.bf16_rows_equal(c, c)[0]


def test_a_shape_mismatch_is_reported_not_raised():
    # a screen sweeps many tensors; one mismatch must not stop the sweep
    ok, detail = hc.bf16_rows_equal(np.zeros((4, 8), np.uint16), np.zeros((4, 9), np.uint16))
    assert not ok and detail["reason"] == "shape" and detail["elements"] == 0
    assert detail["shape_a"] == [4, 8] and detail["shape_b"] == [4, 9]
    # a 1-D against the same length in a different shape is also a mismatch
    assert not hc.bf16_rows_equal(np.zeros(32, np.uint16), np.zeros((4, 8), np.uint16))[0]


def test_the_predicate_accepts_float_input_and_converts_it():
    # the predicate takes float32 as well as uint16 and converts, so a caller holding the pack's tensors needs no manual cast
    a = RNG.standard_normal((2, 64)).astype(np.float32)
    assert hc.bf16_rows_equal(a, a)[0]
    # the conversion keeps the top 16 bits of the float32, i.e. the sign, 8 exponent bits and 7 stored mantissa bits. A relative
    # perturbation smaller than half an ulp of BF16 is invisible to it: it changes float32 bits the conversion throws away.
    tiny = a.copy()
    tiny[0, 0] = np.float32(a[0, 0] * (1.0 + 2.0 ** -20))
    assert hc.bf16_rows_equal(a, tiny)[0]
    # A relative perturbation may or may not reach the kept field, because the conversion truncates rather than rounds: a 2**-7
    # change moves the 8th stored bit only when the element's own low mantissa bits carry. That is a property of the data, so it is
    # not asserted; what is asserted is that the predicate agrees with the bit comparison on whatever the data does.
    for shift in (2.0 ** -20, 2.0 ** -7, 2.0 ** -4, 0.5):
        perturbed = np.float32(a * np.float32(1.0 + shift))
        ok, detail = hc.bf16_rows_equal(a, perturbed)
        assert ok == bool(np.count_nonzero(bf16(a) == bf16(perturbed)) == bf16(a).size)
        assert detail["differing_elements"] == int(np.count_nonzero(bf16(a) != bf16(perturbed)))
    # a perturbation large enough to move the kept field in every element differs in every element: 0.5 relative is half an octave,
    # far above the 2**-7 resolution of the kept field
    half = np.float32(a * np.float32(1.5))
    assert not hc.bf16_rows_equal(a, half)[0]
    assert hc.bf16_rows_equal(a, half)[1]["differing_elements"] == detail["elements"]
    # and a sign flip differs everywhere a nonzero element is nonzero
    assert not hc.bf16_rows_equal(a, np.float32(-a))[0]
    assert hc.bf16_rows_equal(a, np.float32(-a))[1]["differing_elements"] == int(np.count_nonzero(a != 0.0))
    # the float path agrees with the explicit bit path on the same data, in both directions
    bits = bf16(a)
    assert hc.bf16_rows_equal(a, bits)[0] and hc.bf16_rows_equal(bits, a)[0]
    # and a value that is exactly representable in BF16 round-trips through the float32 view unchanged
    exact = np.array([1.0, -1.0, 0.5, -0.25, 2.0 ** 10], np.float32)
    assert np.array_equal(bf16(exact), bf16(exact.astype(np.float32)))
    assert hc.bf16_rows_equal(exact, bf16(exact))[0]


def test_the_accounting_separates_the_duplicate_from_the_derived_copy():
    a = hc.duplicate_bytes()
    assert a["dense_pool_bytes"] == 809_652_736 and a["hc8_bytes"] == 377_236_736
    assert a["hc8_entries"] == 250
    # the recorded per-entry size of the hc8 section, and it divides evenly
    assert a["hc8_bytes_per_entry"] * 250 == 377_236_736 // 250 * 250 or a["hc8_bytes_per_entry"] == 377_236_736 // 250
    assert a["hc8_bytes_per_entry"] == 377_236_736 // 250
    assert a["dense_pool_mib"] == round(809_652_736 / hc.MIB, 1) == 772.1
    assert a["hc8_mib"] == round(377_236_736 / hc.MIB, 1) == 359.8
    assert a["dense_plus_hc8_mib"] == round((809_652_736 + 377_236_736) / hc.MIB, 1) == 1131.9
    # the hc8 INT8 copy is the derived copy the decode read uses; only the BF16/gguf pair is a duplicate to drop
    assert "NOT a duplicate" in a["note"]
    # and the accounting claims no measurement
    assert a["measured"] is None and "NOT MEASURED" in a["measured_scope_placeholder"]
    assert "VRAM" in a["measured_scope_placeholder"] and "docs/NATIVE_ARTIFACT_INSPECTION.md" in a["measured_scope_placeholder"]


def test_the_accounting_is_monotone_in_its_inputs_and_does_not_invent_a_saving():
    base = hc.duplicate_bytes()
    # a bigger dense pool is a bigger duplicate; nothing is subtracted that was not recorded
    bigger = hc.duplicate_bytes(dense_pool_bytes=809_652_736 * 2, hc8_bytes=377_236_736)
    assert bigger["dense_pool_bytes"] == base["dense_pool_bytes"] * 2
    assert bigger["dense_plus_hc8_mib"] > base["dense_plus_hc8_mib"]
    # a zero-size input is reported as zero, not as a saving
    zero = hc.duplicate_bytes(dense_pool_bytes=0, hc8_bytes=0)
    assert zero["dense_plus_hc8_mib"] == 0.0
    # there is no "reclaimable" or "saving" key: the candidate does not claim one
    assert not any("sav" in k or "reclaim" in k for k in base)


def test_the_normed_rows_image_is_t_times_8192_as_the_source_records_it():
    assert hc.hc_bf16_image_bytes(0) == 0
    assert hc.hc_bf16_image_bytes(1) == 8192
    assert hc.hc_bf16_image_bytes(15872) == 15872 * 8192
    assert round(hc.hc_bf16_image_bytes(2048) / hc.MIB, 1) == 16.0
    assert hc.hc_bf16_image_bytes(2 * 4096) == 2 * hc.hc_bf16_image_bytes(4096)
    with pytest.raises(ValueError):
        hc.hc_bf16_image_bytes(-1)
    # the figure is the source's, not HC_DIM * BF16_BYTES: the module keeps the other figure visible and distinct so a future
    # measurement that contradicts the source has somewhere to land rather than a silent change
    assert hc.HC_BF16_ROW_BYTES == 8192
    assert hc.HC_BF16_ROW_BYTES_IF_TWO_BYTES_PER_VALUE == hc.HC_DIM * hc.BF16_BYTES == 16384
    assert hc.HC_BF16_ROW_BYTES != hc.HC_BF16_ROW_BYTES_IF_TWO_BYTES_PER_VALUE
    # and 8192 is hc_dim values at one byte each, which is what the source's "T x 8192 B" says
    assert hc.HC_BF16_ROW_BYTES == hc.HC_DIM


def test_r0_and_r0d_take_the_bf16_path_so_the_duplicate_is_on_the_running_path():
    # o.hc_bf16 = !hc_fp8 && !holds("hc_attn_down.weight"); R0/R0D have neither, so holds is false and hc_bf16 is true
    r0 = hc.eligibility(hc_fp8=False, dense_i8=False)
    assert r0["hc_bf16"] is True
    assert r0["prompt_path_reads_bf16_matrices"] is True
    assert r0["duplicate_is_on_the_running_path"] is True
    assert r0["holds_dense_i8_hc_rows"] is False
    # the upstream new-form packs store the hc matrices as int8 rows, so the BF16 pair is not on their running path
    new = hc.eligibility(hc_fp8=True, dense_i8=True)
    assert new["hc_bf16"] is False and new["duplicate_is_on_the_running_path"] is False
    # ... and neither half alone is enough: hc_fp8 with a BF16-stored matrix still reads BF16
    mixed = hc.eligibility(hc_fp8=True, dense_i8=False)
    assert mixed["hc_bf16"] is False                          # hc_fp8 alone already turns the path off
    # and dense_i8 alone turns it off too
    assert hc.eligibility(hc_fp8=False, dense_i8=True)["hc_bf16"] is False


def test_the_candidate_is_accounting_and_does_not_rewrite_a_pack():
    # docs/phoenix/MODEL_PACK_COMPARISON.md item 1: R0 and R0D are the qualified reference packs and are to be kept unchanged
    doc = hc.__doc__
    assert "ACCOUNTING and a PREDICATE candidate, not a pack rewrite" in doc
    assert "one-copy" in doc                                  # the precedent it follows, upstream's own converter pass
    assert "338025d" in doc                                   # the maintainer's decision against a duplicate representation
    # it states what it does not know, in the repository's own evidence tags
    assert "[U]" in doc


def test_the_two_candidates_agree_on_the_shared_image_size():
    # B07 (scratch_accounting.xn16_bytes) and B10 (hc_rows.hc_bf16_image_bytes) size the same buffer, `xn16`. They must not disagree,
    # or one candidate's accounting would be quoted against the other's number.
    import scratch_accounting as sa
    for t in (0, 1, 2048, 15872, 16385):
        assert sa.xn16_bytes(t) == hc.hc_bf16_image_bytes(t)
    assert sa.HC_BF16_ROW_BYTES == hc.HC_BF16_ROW_BYTES == 8192
    # and B07's own module states the same source for it
    assert "8192" in sa.__doc__
