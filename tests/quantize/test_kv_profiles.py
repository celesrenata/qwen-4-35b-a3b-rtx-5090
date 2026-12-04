"""KV profile tests: invariants, f6 properties, rotation math, and a read-only cross-check against RATFIRE's reference."""
import os
import pathlib
import sys

import numpy as np
import pytest
from hypothesis import given, settings, strategies as st
from hypothesis.extra import numpy as hnp

from foxfire_quantize import kv_profiles as kv
from foxfire_quantize import nvfp4_ref as nf
import vram_budget as vb

RATFIRE_DIR = pathlib.Path(os.environ.get(
    "RATFIRE_NVFP4_ACCURACY_DIR",
    "/Users/celes/sources/celesrenata/inkling-2-mini-rtx-5090/tools/nvfp4-accuracy"))


# ------------------------------------------------------------------ profile table
def test_profile_ids_and_roles():
    assert list(kv.PROFILES) == ["KV-0", "KV-1", "KV-2", "KV-3", "KV-4"]
    assert kv.PROFILES["KV-0"].role == "oracle" and kv.PROFILES["KV-1"].role == "fallback"
    assert kv.PROFILES["KV-3"].role == "preferred-candidate"
    assert all(p.state in kv.STATES for p in kv.PROFILES.values())
    # nothing is above implemented: no GPU / real-weight qualification exists yet
    assert all(kv.STATES.index(p.state) <= kv.STATES.index("implemented") for p in kv.PROFILES.values())


def test_bytes_match_vram_budget_table():
    b = {"KV-0": vb.KV["bf16 (2 B/elem)"], "KV-1": vb.KV["fp8 e4m3, no scales"],
         "KV-2": vb.KV["basalt nvfp4 rotated (144 B/head, kv_q4.hpp comment)"]}
    for pid, v in b.items():
        assert kv.PROFILES[pid].bytes_per_cell() == v
    assert kv.PROFILES["KV-3"].bytes_per_cell() == kv.PROFILES["KV-2"].bytes_per_cell()   # same wire format


def test_production_validation_pins_indexer_and_gdn():
    kv.validate_kv_policy("KV-3")
    with pytest.raises(kv.KVPolicyError):
        kv.validate_kv_policy("KV-3", indexer_cache="fp8")
    with pytest.raises(kv.KVPolicyError):
        kv.validate_kv_policy("KV-3", gdn_state="omit")
    with pytest.raises(kv.KVPolicyError):
        kv.validate_kv_policy("KV-0")                    # oracle is not a production target
    kv.validate_kv_policy("KV-0", production=False)
    with pytest.raises(kv.KVPolicyError):
        kv.validate_kv_policy("KV-9")


def test_hybrid_requires_evidence_and_a_real_mix():
    layers = list(range(10))
    mixed = {l: ("KV-3" if l < 5 else "KV-2") for l in layers}
    with pytest.raises(kv.KVPolicyError):
        kv.validate_hybrid(mixed, None)
    ev = {l: {"rel_l2_f6": 0.09, "rel_l2_native": 0.10} for l in range(5)}
    kv.validate_hybrid(mixed, ev)
    with pytest.raises(kv.KVPolicyError):
        kv.validate_hybrid({l: "KV-3" for l in layers}, ev)
    with pytest.raises(kv.KVPolicyError):
        kv.validate_hybrid({l: "KV-2" for l in range(9)}, ev)
    with pytest.raises(kv.KVPolicyError):
        kv.validate_hybrid({**mixed, 0: "KV-1"}, ev)
    assert kv.hybrid_bytes_per_cell(mixed) == 10 * kv.PROFILES["KV-2"].bytes_per_cell()


# ------------------------------------------------------------------ rotations
@pytest.mark.parametrize("rot", kv.ROTATIONS)
def test_rotations_are_orthonormal_and_preserve_dot_products(rot):
    rng = np.random.default_rng(0)
    q, k = rng.standard_normal((5, 256)).astype(np.float32), rng.standard_normal((7, 256)).astype(np.float32)
    np.testing.assert_allclose(kv.rotate(q, rot) @ kv.rotate(k, rot).T, q @ k.T, rtol=1e-4, atol=1e-4)
    np.testing.assert_allclose(kv.rotate(kv.rotate(k, rot), rot), k, atol=1e-5)          # involution


# ------------------------------------------------------------------ writers
rows = hnp.arrays(np.float32, st.tuples(st.integers(1, 8), st.just(256)), elements=st.floats(-50, 50, width=32))


@settings(max_examples=100, deadline=None)
@given(rows)
def test_f6_never_worse_per_block_and_bounded_scale_codes(x):
    xb = x.reshape(-1, 16)
    _, s_l, dq_l = kv.quantize_nvfp4_blocks(xb, "legacy")
    _, s_f, dq_f = kv.quantize_nvfp4_blocks(xb, "f6")
    sse_l = ((xb.astype(np.float64) - dq_l) ** 2).sum(1)
    sse_f = ((xb.astype(np.float64) - dq_f) ** 2).sum(1)
    assert (sse_f <= sse_l + 1e-12).all()
    assert ((s_f >= 1) & (s_f <= 126)).all()


@settings(max_examples=60, deadline=None)
@given(rows, st.sampled_from(["legacy", "f6"]))
def test_pack_unpack_matches_writer_dequant_and_f6_uses_the_legacy_reader(x, rule):
    xb = x.reshape(-1, 16)
    codes, sc, dq = kv.quantize_nvfp4_blocks(xb, rule)
    packed = kv.pack_row_bytes(codes, sc)
    assert packed.shape == (x.shape[0], 144)                       # 128 B codes + 16 B scales, no padding
    np.testing.assert_array_equal(kv.unpack_row_bytes(packed), dq.reshape(x.shape))


def test_zero_rows_and_nonfinite():
    c, s, dq = kv.quantize_nvfp4_blocks(np.zeros((4, 16), np.float32), "f6")
    assert not dq.any() and (nf.E4M3[s] == 6 * kv.SCALE_FLOOR / 6).all()      # floor scale 2**-9
    with pytest.raises(nf.NonFiniteInputError):
        kv.quantize_nvfp4_blocks(np.full((1, 16), np.nan, np.float32), "f6")


def test_f6_improves_outlier_blocks_known_case():
    """One block whose amax sits so that the /6 scale wastes the grid: values 0..? crafted so amax/4 wins."""
    x = np.zeros((1, 16), np.float32)
    x[0, :8] = 4.0          # amax 4: amax/6 -> grid {0.67 step...}; amax/4 puts 4 exactly on code 6 (value 4)
    x[0, 8:] = 3.0
    _, _, dq_l = kv.quantize_nvfp4_blocks(x, "legacy")
    _, s_f, dq_f = kv.quantize_nvfp4_blocks(x, "f6")
    assert ((x - dq_f) ** 2).sum() < ((x - dq_l) ** 2).sum() or np.array_equal(dq_f, dq_l)
    assert ((x - dq_f) ** 2).sum() == 0                  # 3 and 4 are both exact grid points at scale 1


def test_attention_fidelity_ordering_on_synthetic_keys():
    """SYNTHETIC data. Ordering sanity only: oracle exact, FP8 better than NVFP4, f6 no worse than legacy on output."""
    rng = np.random.default_rng(3)
    k = (rng.standard_normal((512, 256)) * rng.lognormal(0, 0.7, 256)).astype(np.float32)   # channel outliers
    v = rng.standard_normal((512, 256)).astype(np.float32)
    q = rng.standard_normal((16, 256)).astype(np.float32)
    r = {pid: kv.attention_fidelity(q, k, v, pid)["output"]["rel_l2"] for pid in ("KV-0", "KV-1", "KV-2", "KV-3")}
    assert r["KV-0"] == 0.0
    assert r["KV-1"] < r["KV-2"]
    assert r["KV-3"] <= r["KV-2"] * 1.02


def test_block_sse_comparison_reports_f6_gain():
    rng = np.random.default_rng(4)
    c = kv.block_sse_comparison(rng.standard_normal((256, 256)).astype(np.float32))
    assert c["sse_ratio_f6_over_legacy"] <= 1.0 and 0.0 <= c["fraction_blocks_using_c4"] <= 1.0


# ------------------------------------------------------------------ capacity
def test_capacity_matrix_is_labelled_theoretical():
    m = kv.capacity_matrix()
    assert len(m) == 4 * len(kv.CONTEXTS) and all(r["basis"] == "theoretical bound" for r in m)
    one_m = {r["profile"]: r["total_gib"] for r in m if r["positions"] == 1_048_576}
    assert one_m["KV-2"] == one_m["KV-3"] < one_m["KV-1"] < one_m["KV-0"]
    assert one_m["KV-3"] == pytest.approx((576 + 128) * 10 * 1_048_576 / 2 ** 30)


# ------------------------------------------------------------------ cross-check with RATFIRE (read-only)
@pytest.mark.skipif(not (RATFIRE_DIR / "nvfp4_eval.py").exists(), reason="RATFIRE nvfp4-accuracy tools not present")
@pytest.mark.parametrize("mode", ["legacy", "f6"])
def test_block_writer_matches_ratfire_reference(mode):
    """Compare block scale codes and dequantized values with Inkling's own NumPy reference on identical 16-blocks.
    The Inkling checkout is imported read-only (bytecode writing disabled) and never modified."""
    old = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(RATFIRE_DIR))
    try:
        import nvfp4_eval as ne
    finally:
        sys.path.remove(str(RATFIRE_DIR))
        sys.dont_write_bytecode = old
    rng = np.random.default_rng(11)
    xb = (rng.standard_normal((4000, 16)) * rng.lognormal(0, 1.0, (4000, 1))).astype(np.float32)
    ref_dq, ref_codes, ref_sc = ne.quantize_blocks(mode, xb)
    codes, sc, dq = kv.quantize_nvfp4_blocks(xb, mode, "f32fma")
    # the mathematical and rounding contracts are identical, so agreement is exact: scale codes, E2M1 codes and values
    np.testing.assert_array_equal(sc, ref_sc)
    np.testing.assert_array_equal(codes, ref_codes)
    np.testing.assert_array_equal(dq, ref_dq)
