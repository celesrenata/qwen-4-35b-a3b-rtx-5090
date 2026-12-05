"""FEAT-007 step 1: the allocation equations of the main session and the MTP draft state, recomputed from source component formulas."""
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import alloc_breakdown as ab  # noqa: E402

DOC = ROOT / "docs" / "HAWKEYE_ALLOCATION.md"


@pytest.mark.parametrize("fmt,part,n,measured", [(f, p, n, m) for (f, p), pts in ab.MEASURED.items() for n, m in pts.items()])
def test_every_measured_point_is_reproduced_to_the_byte(fmt, part, n, measured):
    comp = ab.session(n, fmt)[1] if part == "main" else ab.draft(n, fmt)[1]
    assert comp == measured


def test_measured_points_are_the_documented_values():
    assert ab.MEASURED[("nvfp4", "main")] == {8192: 133_458_944, 16384: 193_342_464, 32768: 313_109_504, 65536: 552_643_584}
    assert ab.MEASURED[("nvfp4", "draft")][65536] == 46_206_432 and ab.MEASURED[("fp16", "main")][32768] == 795_453_696


def test_equations_fall_out_of_the_components():
    for key, (fixed, slope) in ab.EQUATIONS.items():
        assert ab.fixed_and_slope(list(ab.MEASURED[key].items())) == (fixed, slope)
    assert ab.EQUATIONS[("nvfp4", "main")] == (73_575_424, 7_310)
    assert ab.check_decomposition("nvfp4") and ab.check_decomposition("fp16")
    f = sum(x for _, x, _ in ab.draft_decomposition("nvfp4"))
    s = sum(y for _, _, y in ab.draft_decomposition("nvfp4"))
    assert (f, s) == (3_552, 705)
    assert (sum(x for _, x, _ in ab.draft_decomposition("fp16")), sum(y for _, _, y in ab.draft_decomposition("fp16"))) == (3_488, 2_177)


def test_the_fixed_terms_sum_to_73575424():
    leaves = {n: f for n, f, _ in ab.decomposition("nvfp4")}
    assert sum(leaves.values()) == 73_575_424
    assert leaves["gdn_state (30 layers x recurrent + conv)"] == 30 * (128 * 32 * 128 + 8192 * 3) * 4 == 65_863_680
    assert leaves["PLE history"] == 9 * 8192 * 4


def test_owner_hypothesis_is_confirmed_with_the_270_decomposed():
    h = ab.hypothesis()
    assert (h["slope"], h["attention_kv_codes_and_scales"], h["fp32_indexer_pooled_keys"], h["other"]) == (7310, 5760, 1280, 270)
    assert h["other_terms"] == {"rope_tables": 256.0, "cell_scores_buffer": 4.0, "page_table": 10.0}


def test_the_indexer_keys_are_inside_the_kv_cuda0_figure():
    s = ab.per_position_slope("nvfp4")
    assert s["idx_pooled"] == 1280 and s["total"] == 7310


def test_k_is_not_determined_by_the_measured_bytes():
    assert ab.k_sensitivity()[8] == ab.k_sensitivity()[10]      # moe buffers differ by 32 B: hidden by the 256-byte alignment


def test_indexer_saving_950_vs_960():
    assert ab.indexer_saving("codes_only") == (960, 320)
    assert ab.indexer_saving("row") == (950.0, 330.0)
    assert ab.indexer_saving("g32") == (920.0, 360.0)


def test_stretch_arithmetic_no_double_count():
    r = ab.stretch()["configs"]
    base = r["baseline_mtp"]
    assert base["main_slope_B_per_pos"] == 7310 and not base["reaches_stretch"]
    fp8 = r["fp8_idx_row_mtp"]
    assert fp8["main_slope_B_per_pos"] == 7310 - 950
    # FP8 on the main indexer and the DFlash2 swap act on disjoint terms: the combined saving is the sum of the two
    both = r["fp8_idx_row_dflash2_bf16"]
    swap = r["dflash2_bf16"]
    assert both["need_MiB"] == pytest.approx(swap["need_MiB"] - 950 * ab.STRETCH / (1 << 20))
    assert both["drafter_B"] == swap["drafter_B"]          # the drafter row set (no MTP indexer rows) is not credited an FP8 saving
    assert r["dflash2_nvfp4"]["need_MiB"] < r["dflash2_bf16"]["need_MiB"]


def test_doc_blocks_are_current():
    text = DOC.read_text()
    for name, body in (("hawkeye-components", ab.markdown_table()), ("hawkeye-equations", ab.render_equations()), ("hawkeye-checks", ab.render_checks()),
                       ("hawkeye-stretch", ab.render_stretch())):
        a, b = f"<!-- BEGIN GENERATED: {name} -->\n", f"<!-- END GENERATED: {name} -->"
        assert a in text and b in text, name
        assert text.split(a)[1].split(b)[0] == body, name


def test_cli_check_exit_zero():
    assert ab.main(["check"]) == 0
