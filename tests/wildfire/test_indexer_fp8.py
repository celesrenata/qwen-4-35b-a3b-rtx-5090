"""FEAT-007 step 4: the CPU reference of the FP8 indexer key storage (tools/wildfire/indexer_fp8.py). Everything here is class `synthetic`:
it tests the arithmetic and the metrics, not Qwen4 retrieval quality."""
import pathlib
import sys

import numpy as np
from hypothesis import given, settings, strategies as st

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import foxfire_env  # noqa: E402,F401
from foxfire_quantize import nvfp4_ref as nf  # noqa: E402
import indexer_fp8 as ix  # noqa: E402

rows = st.lists(st.floats(-500, 500, allow_nan=False, allow_infinity=False, width=32), min_size=128, max_size=128)


def test_class_label_is_synthetic():
    assert ix.CLASS == "synthetic" and "SYNTHETIC" in ix.__doc__
    assert ix.report(ctxs=(8192,), modes=("row",), top_blocks=(512,))["class"] == "synthetic"


def test_e4m3_round_matches_the_reference_table():
    # every positive E4M3 value is a fixed point; midpoints between neighbours round to the even code (nvfp4_ref's own encoder)
    vals = nf.E4M3[:127].astype(np.float32)
    assert np.array_equal(ix.e4m3_round(vals), vals)
    assert np.array_equal(ix.e4m3_round(-vals), -vals)
    mids = ((vals[1:].astype(np.float64) + vals[:-1]) / 2).astype(np.float32)
    exact = (mids.astype(np.float64) * 2 == vals[1:].astype(np.float64) + vals[:-1])
    exact &= mids >= 2.0 ** -9                  # nvfp4_ref clamps its encoder to the smallest subnormal; zero is a value here
    codes = nf.e4m3_encode(mids[exact])
    assert np.array_equal(ix.e4m3_round(mids[exact]), nf.E4M3[codes].astype(np.float32))
    assert ix.e4m3_round(np.float32(1e6)) == 448.0 and ix.e4m3_round(np.float32(-1e6)) == -448.0


@given(rows)
@settings(max_examples=60, deadline=None)
def test_quantize_is_idempotent_in_value_and_bounded_in_error(x):
    k = np.asarray([x], np.float32)
    for mode in ("row", "g32"):
        d, nbytes = ix.quantize_rows(k, mode)
        assert d.shape == k.shape and nbytes == {"row": 132, "g32": 144}[mode]
        amax = np.abs(k).max()
        # per element error is at most half an E4M3 step of the scaled value: relative 2^-4 of the group amax at worst
        assert np.abs(d - k).max() <= amax * 2.0 ** -4 + 1e-30
        # a second pass changes nothing beyond one float32 ulp of the scale
        d2, _ = ix.quantize_rows(d, mode)
        assert np.allclose(d2, d, rtol=2e-7, atol=0)


def test_zero_row_and_saturation():
    z = np.zeros((2, 128), np.float32)
    for mode in ("row", "g32", "unscaled"):
        assert not np.any(ix.quantize_rows(z, mode)[0])
    big = np.full((1, 128), 1e4, np.float32)
    assert np.all(ix.quantize_rows(big, "unscaled")[0] == 448.0)          # no scale: saturates (a row that large must not reach the cache)
    assert np.allclose(ix.quantize_rows(big, "row")[0], big, rtol=1e-6)    # a row scale keeps it


def test_bytes_per_block_and_savings():
    assert [ix.bytes_per_block(m) for m in ("fp32", "unscaled", "row", "g32")] == [512, 128, 132, 144]
    # per position over 10 layers: 1,280 now, 320 / 330 / 360 stored, saving 960 / 950 / 920 (docs/HAWKEYE_ALLOCATION.md section 5)
    per_pos = {m: ix.bytes_per_block(m) * 10 / ix.IDX_BLOCK for m in ("fp32", "unscaled", "row", "g32")}
    assert per_pos == {"fp32": 1280.0, "unscaled": 320.0, "row": 330.0, "g32": 360.0}


def test_fp32_mode_is_exact_and_sets_agree():
    pl = ix.evaluate(8192, "fp32", layers=2, n_queries=2)
    assert all(p["recall"] == 1.0 and p["jaccard"] == 1.0 for p in pl)


def test_metrics_on_known_sets():
    a, b = {1, 2, 3, 4}, {3, 4, 5}
    r, j = ix.recall_jaccard(a, b)
    assert r == 0.5 and j == 2 / 5
    assert ix.recall_jaccard(a, a) == (1.0, 1.0)
    # ties go to the lower index
    assert ix.top_set(np.array([1, 1, 1, 1], np.float32), 2) == {0, 1}


def test_scores_are_the_engines_formula():
    rng = np.random.default_rng(1)
    k = rng.standard_normal((5, 128)).astype(np.float32)
    q = rng.standard_normal((4, 128)).astype(np.float32)
    want = sum(np.maximum(k @ q[h], 0) for h in range(4))
    assert np.allclose(ix.scores(k, q), want, rtol=1e-5)


def test_selection_budget_is_cells_in_source_and_recorded_both_ways():
    assert ix.TOP_CELLS == 2048 and ix.TOP_BLOCKS_SOURCE == 512 and ix.TOP_BLOCKS_SPEC_TEXT == 2048


def test_gates_and_the_synthetic_ranking():
    r = ix.report(ctxs=(8192,), modes=("row", "g32", "unscaled"), top_blocks=(512,))
    by = {(x["mode"], x["q_fp8"]): x for x in r["rows"]}
    # a scale per 32 values is never worse than one per row on outlier-channel keys (synthetic structure built to show it)
    assert by[("g32", False)]["mean_recall"] >= by[("row", False)]["mean_recall"]
    # an FP8 query on top of FP8 keys costs recall
    assert by[("row", True)]["mean_recall"] <= by[("row", False)]["mean_recall"]
    g = ix.gates([{"recall": 1.0}, {"recall": 0.98}])
    assert g["pass"] and not ix.gates([{"recall": 1.0}, {"recall": 0.96}])["pass"] and not ix.gates([{"recall": 0.985}, {"recall": 0.985}])["pass_mean"]


def test_unscaled_cast_fails_on_small_magnitude_keys():
    # FreeToken stores no scale; keys that are not O(1) lose their bits (E4M3 has a floor near 2^-9): the scaled variants do not
    small = ix.evaluate(8192, "unscaled", layers=2, n_queries=2, key_scale=1e-3)
    scaled = ix.evaluate(8192, "row", layers=2, n_queries=2, key_scale=1e-3)
    assert np.mean([p["recall"] for p in small]) < np.mean([p["recall"] for p in scaled])
