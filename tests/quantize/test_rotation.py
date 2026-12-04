"""Rotation axis for partial RoPE: unquantised equivalence comes before any quantisation measurement (IGNITION section 6)."""
import numpy as np
import pytest

from foxfire_quantize import rotation_study as rs

JUSTIFIED = [(k, s) for k, s in rs.VARIANTS if rs.variant_matrix(k, s) is not None]
NOT_JUSTIFIED = [(k, s) for k, s in rs.VARIANTS if rs.variant_matrix(k, s) is None]


def test_rope_layout_matches_engine_kernel():
    rng = np.random.default_rng(0)
    x = rng.standard_normal((5, 256))
    y = rs.partial_rope(x, np.arange(5, dtype=float) + 3)
    assert np.array_equal(y[:, 64:], x[:, 64:])                      # channels 64..255 pass through
    assert not np.allclose(y[:, :64], x[:, :64])
    # pair p is (p, p + 32): its 2-norm is preserved by the rotation and no other channel enters
    for p in (0, 7, 31):
        assert np.allclose(np.hypot(y[:, p], y[:, p + 32]), np.hypot(x[:, p], x[:, p + 32]))


def test_rope_scores_depend_only_on_relative_position():
    rng = np.random.default_rng(1)
    q, k = rng.standard_normal((1, 256)), rng.standard_normal((1, 256))
    a = rs.partial_rope(q, np.array([10.0])) @ rs.partial_rope(k, np.array([3.0])).T
    b = rs.partial_rope(q, np.array([510.0])) @ rs.partial_rope(k, np.array([503.0])).T
    assert np.allclose(a, b)


@pytest.mark.parametrize("kind,sub", JUSTIFIED)
def test_unquantised_equivalence_after_rope(kind, sub):
    assert rs.equivalence_error(kind, sub, order="after_rope")["max_abs_diff"] < 1e-12


@pytest.mark.parametrize("kind,sub", JUSTIFIED)
def test_before_rope_is_exact_only_for_variants_that_commute_with_rope(kind, sub):
    r = rs.equivalence_error(kind, sub, order="before_rope")
    if r["commutes_with_rope"]:
        assert r["max_abs_diff"] < 1e-12
    else:
        assert r["max_abs_diff"] > 1e-3, "a transform that does not commute with RoPE must break equivalence before RoPE"


def test_only_non_rotary_subspace_variants_commute_with_rope():
    for kind, sub in JUSTIFIED:
        t = rs.variant_matrix(kind, sub)
        touches_rotary = np.abs(t[:64] - np.eye(256)[:64]).max() > 1e-12 or np.abs(t[:, :64] - np.eye(256)[:, :64]).max() > 1e-12
        assert rs.commutes_with_rope(t) == (not touches_rotary), (kind, sub)


def test_native_engine_variant_r256_mixes_rotary_and_non_rotary_channels():
    assert rs.mixes_rotary_and_nonrotary(rs.variant_matrix("r256", "all"))
    assert rs.mixes_rotary_and_nonrotary(rs.variant_matrix("r128", "all"))        # the first half holds channels 0..127
    assert not rs.mixes_rotary_and_nonrotary(rs.variant_matrix("r16", "all"))


def test_unjustified_variants_are_those_whose_block_does_not_fit_the_subspace():
    assert set(NOT_JUSTIFIED) == {("r128", "rotary"), ("r256", "rotary"), ("r256", "nonrotary")}


@pytest.mark.parametrize("kind,sub", JUSTIFIED)
def test_every_variant_is_orthogonal(kind, sub):
    t = rs.variant_matrix(kind, sub)
    assert np.allclose(t @ t.T, np.eye(256), atol=1e-12)


def test_per_cell_independence_so_rollback_and_prefix_reuse_are_safe():
    """Rotation and the 16-value scale groups act within one cell's 256-channel row: rewriting a cell cannot change another."""
    import foxfire_env  # noqa: F401
    from foxfire_quantize import kv_profiles as kv
    rng = np.random.default_rng(5)
    x = rng.standard_normal((6, 256)).astype(np.float32)
    k_all, _ = kv.quantize_kv_rows(x, x, "F3", rotation="r256")
    y = x.copy()
    y[3] = rng.standard_normal(256)
    k_new, _ = kv.quantize_kv_rows(y, y, "F3", rotation="r256")
    assert np.array_equal(np.delete(k_all, 3, axis=0), np.delete(k_new, 3, axis=0))
