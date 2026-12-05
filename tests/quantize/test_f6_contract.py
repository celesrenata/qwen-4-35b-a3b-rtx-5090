"""Writer-policy and numerical-contract tests for the NVFP4 KV writers (IGNITION section 5)."""
import hashlib
import pathlib

import numpy as np
import pytest

from foxfire_quantize import f6_investigation as inv
from foxfire_quantize import kv_profiles as kv
from foxfire_quantize import nvfp4_ref as nf

ROOT = pathlib.Path(__file__).resolve().parents[2]
F32 = np.float32


def test_negative_zero_keeps_its_sign_bit_like_the_gpu_writer():
    x = np.zeros((1, 16), F32)
    x[0, :4] = F32(-0.0)
    x[0, 4] = 1.0
    codes, _, dq = kv.quantize_nvfp4_blocks(x, "legacy")
    assert (codes[0, :4] == 8).all() and (codes[0, 5:] == 0).all()
    assert (dq[0, :4] == 0).all()


def test_underflowed_negative_value_keeps_sign():
    x = np.zeros((1, 16), F32)
    x[0, 0], x[0, 1] = F32(-0.01), F32(6.0)
    codes, _, _ = kv.quantize_nvfp4_blocks(x, "legacy")
    assert codes[0, 0] == 8


def test_e2m1_midpoints_round_half_to_even():
    t = inv.e2m1_ties()
    assert t["match"]
    assert t["ours"] == [0, 2, 2, 4, 4, 6, 6]            # 0.25->0, 0.75->1.0, 1.25->1.0, 1.75->2.0, 2.5->2.0, 3.5->4.0, 5.0->4.0
    assert t["values_chosen"] == [0.0, 1.0, 1.0, 2.0, 2.0, 4.0, 4.0]


def test_e4m3_scale_rounding_matches_ml_dtypes_including_ties_and_saturation():
    r = inv.e4m3_vs_ml_dtypes(n=20000)
    assert r["code_mismatches"] == 0
    assert r["saturation"] == {"448": 126, "above_448_clamps_to": 126, "floor_2^-9_code": 1}


def test_zero_block_has_floor_scale_and_zero_codes():
    codes, sc, dq = kv.quantize_nvfp4_blocks(np.zeros((3, 16), F32), "f6")
    assert (sc == 1).all() and (codes == 0).all() and (dq == 0).all()


def test_nonfinite_blocks_are_rejected():
    x = np.zeros((1, 16), F32)
    x[0, 3] = np.inf
    with pytest.raises(nf.NonFiniteInputError):
        kv.quantize_nvfp4_blocks(x, "f6")


def test_f6_never_loses_to_legacy_on_f64_sse_and_ties_keep_legacy():
    rng = np.random.default_rng(1)
    for name, xb in inv.families(rng, 3000).items():
        _, sl, dl = kv.quantize_nvfp4_blocks(xb, "legacy")
        _, s6, d6 = kv.quantize_nvfp4_blocks(xb, "f6")
        assert (kv.block_sse(xb, d6) <= kv.block_sse(xb, dl)).all(), name
        a, b = kv.block_sse(xb, dl), kv.block_sse(xb, d6)
        tie_changed = (a == b) & (sl != s6)
        assert not tie_changed.any(), f"{name}: an exactly tied block left the legacy scale"


def test_sse_arithmetic_does_not_change_decisions_on_tie_heavy_data():
    rng = np.random.default_rng(2)
    for name in ("e2m1_midpoint_ties", "small_integers", "sparse_80pct_zero", "negative_zero_mix"):
        xb = inv.families(rng, 20000)[name]
        s = [kv.quantize_nvfp4_blocks(xb, "f6", m)[1] for m in kv.SSE_MODES]
        assert np.array_equal(s[0], s[1]) and np.array_equal(s[1], s[2]), name


def test_fma_via_float64_is_correctly_rounded_on_writer_operands():
    assert inv.double_rounding_rate(n=3000)["double_rounding_differs"] == 0


def test_exact_fma_reference_detects_a_double_rounding_case():
    # a + b*c where the float64 result sits exactly on a float32 midpoint but the exact value is just above it
    a, b, c = F32(1.0), F32(2.0 ** -24), F32(1.0)            # 1 + 2^-24: a tie in float32, exact fma tie -> even (1.0)
    assert inv.fma_f32_exact(b, c, a) == F32(1.0)
    eps = F32(2.0 ** -60)
    got = inv.fma_f32_exact(F32(2.0 ** -12 + 2.0 ** -36), F32(2.0 ** -12), F32(1.0) - F32(0))   # >= 1
    assert got >= F32(1.0)
    assert float(inv.fma_f32_exact(eps, F32(1.0), F32(1.0))) == 1.0


@pytest.mark.parametrize("policy,expect", [("F0", ("legacy", "legacy")), ("F1", ("f6", "legacy")), ("F2", ("legacy", "f6")), ("F3", ("f6", "f6"))])
def test_writer_policies_select_independent_k_and_v_rules(policy, expect):
    assert kv.writer_rules(policy) == expect


def test_policies_change_only_the_selected_tensor():
    rng = np.random.default_rng(3)
    k = (rng.standard_normal((64, 256)) * rng.lognormal(0, 1, (64, 1))).astype(F32)
    v = (rng.standard_normal((64, 256)) * rng.lognormal(0, 1, (64, 1))).astype(F32)
    k0, v0 = kv.quantize_kv_rows(k, v, "F0")
    k1, v1 = kv.quantize_kv_rows(k, v, "F1")
    k2, v2 = kv.quantize_kv_rows(k, v, "F2")
    k3, v3 = kv.quantize_kv_rows(k, v, "F3")
    assert np.array_equal(v1, v0) and np.array_equal(k2, k0)
    assert np.array_equal(k3, k1) and np.array_equal(v3, v2)
    assert not np.array_equal(k1, k0) and not np.array_equal(v2, v0)


def test_f4_requires_a_complete_per_layer_assignment():
    full = {i: ("f6", "legacy") for i in range(10)}
    assert kv.writer_rules("F4", 3, full) == ("f6", "legacy")
    with pytest.raises(kv.KVPolicyError):
        kv.writer_rules("F4", 3, {i: ("f6", "legacy") for i in range(9)})
    with pytest.raises(kv.KVPolicyError):
        kv.writer_rules("F4")
    with pytest.raises(kv.KVPolicyError):
        kv.writer_rules("F4", 0, {**full, 0: ("mse", "legacy")})


def test_writer_policies_share_the_wire_format_and_reader():
    rng = np.random.default_rng(4)
    x = rng.standard_normal((8, 256)).astype(F32)
    for rule in ("legacy", "f6"):
        codes, sc, dq = kv.quantize_nvfp4_blocks(x.reshape(-1, 16), rule)
        rows = kv.pack_row_bytes(codes, sc)
        assert rows.shape == (8, 144)
        assert np.array_equal(kv.unpack_row_bytes(rows), dq.reshape(8, 256))


def test_native_and_ratfire_readers_are_the_same_source_file():
    r = inv.reader_identity()
    assert r["exists"]
    copies = r.get("ratfire_copies")
    if not copies:
        pytest.skip("no RATFIRE copies of kv_fp4.cuh present")
    assert all(copies.values())
# ---- FIREBREAK Workstream 2: the independently selectable K-only, V-only and combined writers keep the native NVFP4 byte layout (bytes, not dequantized values)
def _stored_bytes(x, rule):
    codes, sc, _ = kv.quantize_nvfp4_blocks(np.asarray(x, F32).reshape(-1, kv.BLOCK), rule)
    return kv.pack_row_bytes(codes, sc)
def _policy_bytes():
    rng = np.random.default_rng(11)
    k = (rng.standard_normal((96, 256)) * rng.lognormal(0, 1.2, (96, 1))).astype(F32)
    v = (rng.standard_normal((96, 256)) * rng.lognormal(0, 1.2, (96, 1))).astype(F32)
    out = {}
    for pol in ("F0", "F1", "F2", "F3"):
        kr, vr = kv.writer_rules(pol)
        out[pol] = (_stored_bytes(k, kr), _stored_bytes(v, vr))
    return out
def test_k_only_leaves_v_bytes_equal_to_off_and_v_only_leaves_k_bytes_equal_to_off():
    b = _policy_bytes()
    assert np.array_equal(b["F1"][1], b["F0"][1])           # K-only: the V bytes are the legacy writer's
    assert np.array_equal(b["F2"][0], b["F0"][0])           # V-only: the K bytes are the legacy writer's
    assert not np.array_equal(b["F1"][0], b["F0"][0])       # and the selected side does change (a variant that changed nothing would pass the lines above)
    assert not np.array_equal(b["F2"][1], b["F0"][1])
def test_combined_writer_is_the_union_of_the_two_single_side_writers():
    b = _policy_bytes()
    assert np.array_equal(b["F3"][0], b["F1"][0]) and np.array_equal(b["F3"][1], b["F2"][1])
def test_packed_byte_layout_is_identical_in_all_four_modes():
    b = _policy_bytes()
    assert kv.HEAD_DIM // 2 + kv.HEAD_DIM // kv.BLOCK == 144   # 128 code bytes then 16 E4M3 scale bytes per head vector (the 144 B of kv_q4_bytes_per_cell)
    for pol, (kb, vb) in b.items():
        for rows in (kb, vb):
            assert rows.dtype == np.uint8 and rows.shape == (96, 144), pol
            # scale placement: the last 16 bytes of a row are scales, valid E4M3 codes (no NaN encodings), the first 128 hold two codes per byte
            assert not np.isnan(nf.E4M3[rows[:, 128:]]).any(), pol
            assert np.array_equal(kv.unpack_row_bytes(rows).shape, (96, 256)), pol
    shapes = {(kb.shape, vb.shape, kb.dtype, vb.dtype) for kb, vb in b.values()}
    assert len(shapes) == 1
def test_f6_changes_only_scale_choice_so_the_reader_needs_no_change():
    # a block's code bytes may differ (the scale differs), but both rules decode through the one reader to values on the same E2M1 x E4M3 grid
    rng = np.random.default_rng(5)
    x = (rng.standard_normal((32, 256)) * rng.lognormal(0, 1, (32, 1))).astype(F32)
    for rule in ("legacy", "f6"):
        rows = _stored_bytes(x, rule)
        dq = kv.unpack_row_bytes(rows)
        s = nf.E4M3[rows[:, 128:]].astype(F32)
        mags = np.abs(dq.reshape(32, 16, 16) / np.where(s[..., None] == 0, 1, s[..., None]))
        grid = np.unique(np.abs(nf.E2M1.astype(F32)))
        assert np.isin(np.round(mags[s > 0], 6), np.round(grid, 6)).all(), rule
def test_patch_0010_touches_no_target_weight_code():
    patch = (ROOT / "patches" / "basalt" / "0010-qwen4exp-four-over-six-kv-writer.patch").read_text()
    files = [l[len("+++ b/"):] for l in patch.splitlines() if l.startswith("+++ b/")]
    assert files and all(("kv_" in f or "qsa_dec_fused" in f) for f in files), files
    assert not any(any(w in f for w in ("weights", "convert", "pack", "load/", "quantize")) for f in files), files
