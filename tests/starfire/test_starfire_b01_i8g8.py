"""STARFIRE B01: the INT8-group16 pooled indexer key reference (tools/starfire/indexer_i8g8.py).

Everything here is class `synthetic`, like tests/wildfire/test_indexer_fp8.py: these tests check the arithmetic, the byte layout and the
ranking on synthetic keys. They are NOT a retrieval-quality claim about Qwen4 and they are not a GPU result.

Run:  pytest tests/starfire/test_starfire_b01_i8g8.py -q     (no GPU, a few seconds)
"""
import pathlib
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
sys.path.insert(0, str(ROOT / "tools" / "starfire"))
import foxfire_env  # noqa: E402,F401
from foxfire_quantize import nvfp4_ref as nf  # noqa: E402
import indexer_fp8 as ix  # noqa: E402
import indexer_i8g8 as i8  # noqa: E402

ROWS = np.random.default_rng(7).standard_normal((64, i8.IDX_DIM)).astype(np.float32)


def test_the_toggle_value_and_the_evidence_class():
    assert i8.MODE == "i8g8"
    assert i8.CLASS == "synthetic" and "SYNTHETIC" in i8.__doc__
    # the group size is the candidate's defining property: sixteen values a scale, the NVFP4 block size
    assert i8.GROUP == 16 and i8.GROUPS == 8 and i8.IDX_DIM == 128


def test_row_bytes_are_128_codes_plus_8_float32_scales():
    assert i8.ROW_BYTES == 128 + 8 * 4 == 160
    assert i8.bytes_per_block() == 160
    # payload-only per cell over the 10 QSA layers: 10 * row_bytes / IDX_BLOCK
    assert i8.bytes_per_cell() == 10 * 160 / 4 == 400.0
    # CR-03's table total adds 10 B/cell metadata overhead: 10 * row_bytes / IDX_BLOCK + 10
    assert i8.bytes_per_cell_total() == 10 * 160 / 4 + 10 == 410.0
    assert i8.bytes_per_cell_total() == i8.bytes_per_cell() + 10.0
    # the ranking against the representations CR03 already screened, from the same reference (bytes per row)
    assert [ix.bytes_per_block(m) for m in ("fp32", "unscaled", "row", "g32")] == [512, 128, 132, 144]
    assert i8.bytes_per_block() > ix.bytes_per_block("g32")       # group16 costs 16 B more a row than 4 scales a row
    assert i8.bytes_per_block() < ix.bytes_per_block("fp32")


def test_codes_and_scales_are_the_stored_form():
    codes, scales = i8.codes_and_scales(ROWS)
    assert codes.shape == ROWS.shape and codes.dtype == np.int8
    assert scales.shape == (ROWS.shape[0], i8.GROUPS) and scales.dtype == np.float32
    assert np.all(np.abs(codes.astype(np.int32)) <= 127)
    # the scale of a group is its own amax over 127, and a group whose amax is 0 stores scale 0
    amax = np.abs(ROWS.reshape(ROWS.shape[0], i8.GROUPS, i8.GROUP)).max(axis=2)
    live = amax > 0
    assert np.allclose(scales[live], (amax[live] / 127.0).astype(np.float32), rtol=1e-6)
    assert np.all(scales[~live] == 0.0)


def test_decode_is_code_times_scale_and_is_within_half_a_step():
    dec, nbytes = i8.quantize_rows(ROWS)
    codes, scales = i8.codes_and_scales(ROWS)
    assert nbytes == i8.ROW_BYTES
    want = (codes.astype(np.float32) * np.repeat(scales, i8.GROUP, axis=1))
    assert np.array_equal(dec, want)                              # the decode is exactly one float32 multiply per element
    # per-element error is at most half a step of that group's amax: 0.5 * amax_group / 127, plus one float32 ulp of the product
    amax = np.abs(ROWS.reshape(ROWS.shape[0], i8.GROUPS, i8.GROUP)).max(axis=2)
    bound = np.repeat(amax / np.float32(127.0) * np.float32(0.5), i8.GROUP, axis=1)
    tol = bound + np.spacing(np.abs(dec))
    assert np.all(np.abs(dec - ROWS) <= tol)
    # and the bound function agrees with the measured maximum
    assert np.abs(dec - ROWS).max() <= max(i8.error_bound(r) for r in ROWS) + 1e-20


def test_int8_rounding_is_ties_away_from_zero_not_ties_to_even():
    # np.rint rounds 2.5 -> 2 and -2.5 -> -2; the engine's `rn` clamps after rounding away from zero, so 2.5 -> 3 and -2.5 -> -3
    assert i8.int8_round(np.array([2.5, -2.5, 3.5, -3.5, 0.5, -0.5], np.float32)).tolist() == [3.0, -3.0, 4.0, -4.0, 1.0, -1.0]
    # a non-tie is the nearest integer either way
    assert i8.int8_round(np.array([2.4, -2.6, 0.4], np.float32)).tolist() == [2.0, -3.0, 0.0]
    # and the clamp is +-127, not +-128
    assert i8.int8_round(np.array([1e6, -1e6], np.float32)).tolist() == [127.0, -127.0]


def test_zero_and_denormal_groups_store_zero_codes_and_zero_scale():
    z = np.zeros((2, i8.IDX_DIM), np.float32)
    dec, _ = i8.quantize_rows(z)
    assert not np.any(dec)
    codes, scales = i8.codes_and_scales(z)
    assert np.all(codes == 0) and np.all(scales == 0.0)
    # a group whose amax would make the scale denormal in float32 stores scale 0 and codes 0, as the engine's rule says
    tiny = np.zeros((1, i8.IDX_DIM), np.float32)
    tiny[0, : i8.GROUP] = np.float32(2.0 ** -130)
    _, s = i8.codes_and_scales(tiny)
    assert s[0, 0] == 0.0 and not np.any(tiny.reshape(1, i8.GROUPS, i8.GROUP)[0, 0] * s[0, 0] == tiny.reshape(1, i8.GROUPS, i8.GROUP)[0, 0])


def test_a_scale_never_leaks_across_groups():
    # the row is self-contained: each group's scale comes from its own amax, so a change inside one group cannot move another's
    k = np.zeros((1, i8.IDX_DIM), np.float32)
    k[0, 0] = 100.0                                     # group 0 is loud
    k[0, i8.GROUP] = 1.0                                # group 1 is quiet
    _, s0 = i8.codes_and_scales(k)
    k[0, 3] = 250.0                                     # group 0 gets louder
    k[0, i8.GROUP + 3] = -7.0                           # group 1 changes too
    _, s1 = i8.codes_and_scales(k)
    assert s0[0, 1] == pytest.approx(1.0 / 127.0, rel=1e-6)
    assert s1[0, 1] == pytest.approx(7.0 / 127.0, rel=1e-6)      # group 1's scale is its own amax over 127
    # a group whose amax is unchanged keeps its scale exactly, whatever the neighbours do
    k[0, 3] = 100.0                                     # group 0 back to its first value
    k[0, i8.GROUP + 3] = 0.0
    _, s2 = i8.codes_and_scales(k)
    assert np.array_equal(s2, s0)
    # and a scale of 0 (a zero group) never propagates into a neighbour
    z = np.zeros((1, i8.IDX_DIM), np.float32)
    z[0, i8.GROUP] = 1.0
    _, sz = i8.codes_and_scales(z)
    assert sz[0, 0] == 0.0 and sz[0, 1] == pytest.approx(1.0 / 127.0, rel=1e-6)


def test_the_other_representations_are_delegated_not_reimplemented():
    # the screen ranks i8g8 against the representations CR03 already has; those come from the existing reference, byte for byte
    for mode in ("fp32", "row", "g32", "unscaled"):
        a, na = i8.quantize_rows(ROWS, mode)
        b, nb = ix.quantize_rows(ROWS, mode)
        assert np.array_equal(a, b) and na == nb
    with pytest.raises(ValueError):
        ix.quantize_rows(ROWS, "i8g8")                 # the existing reference does not know the new mode; this module does


def test_e4m3_and_int8_have_different_steps_at_the_same_group_amax():
    # INT8's half step is 448/127 = 3.5x the E4M3 one at the same group amax: the candidate buys outlier isolation, not precision
    ratio = i8.CODE_MAX / nf.E4M3_MAX
    assert ratio == pytest.approx(127.0 / 448.0)
    row = np.array([1.0] * 8 + [-1.0] * 8 + [0.0] * 112, np.float32)
    assert i8.error_bound(row) == pytest.approx(0.5 / 127.0)
    assert i8.error_bound(row) > 0.5 / 448.0


def test_the_fp32_arm_of_the_screen_is_exact():
    pl = i8.screen(ctx=8192, layers=2, n_queries=2, modes=("fp32",))
    assert all(p["fp32"]["recall"] == 1.0 and p["fp32"]["jaccard"] == 1.0 for p in pl)


def test_the_screen_ranks_i8g8_above_the_row_scale_and_reports_the_gate():
    r = i8.report(ctx=8192, layers=3, n_queries=2)
    assert r["class"] == "synthetic" and r["row_bytes"]["i8g8"] == 160
    by = {x["mode"]: x for x in r["rows"]}
    # on the synthetic outlier structure the reference builds, a finer group is never worse than one scale a row
    assert by["i8g8"]["mean_recall"] >= by["row"]["mean_recall"]
    assert by["i8g8"]["min_layer_recall"] >= 0.97                      # the layer gate of docs/crown/CR03_INDEXER.md
    assert by["i8g8"]["gate"]["source"].startswith("docs/crown/CR03_INDEXER.md")
    # and the report says out loud that it is not production evidence
    assert "not production evidence" in r["note"]


def test_the_candidate_does_not_change_any_existing_file():
    # the reference this module reuses must still behave as its own tests say: the byte counts of tests/wildfire/test_indexer_fp8.py
    assert [ix.bytes_per_block(m) for m in ("fp32", "unscaled", "row", "g32")] == [512, 128, 132, 144]
    assert ix.CLASS == "synthetic" and ix.GATE_MEAN == 0.99 and ix.GATE_LAYER == 0.97
