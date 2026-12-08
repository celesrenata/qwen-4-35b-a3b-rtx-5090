"""Stage 1 measured inputs of the PHOENIX memory model (tools/phoenix/memory_slopes.py compute_measured)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/phoenix"))
import memory_slopes as ms  # noqa: E402


def test_fp16_slopes_follow_from_the_measured_two_point_allocations():
    # M-01 (1,024 cells) and M-06 (32,768 cells) kv_alloc main_bytes, and the draft bytes at 1,024, 8,192 and 32,768 cells
    main = {1024: 96_139_776, 32768: 795_142_656}
    draft = {1024: 2_231_712, 8192: 17_829_280, 32768: 71_306_656}
    m = ms.STAGE1_MEASURED
    assert (main[32768] - main[1024]) // (32768 - 1024) == m["main_slope_bytes_fp16"]
    assert main[1024] - 1024 * m["main_slope_bytes_fp16"] == m["main_fixed_bytes_fp16"]
    for cells, b in draft.items():
        assert m["draft_fixed_bytes_fp16"] + cells * m["draft_slope_bytes_fp16"] == b
    assert 3_552 + 8192 * 704 == m["draft_bytes_nvfp4_at_8192"]


def test_compute_measured_changes_only_the_measured_inputs():
    r = ms.compute_measured()
    assert r["extra_session_fixed_delta_bytes"] == -11_520
    assert r["free_after_reserve_mib"] == 10_042 and r["free_delta_vs_model_mib"] == -4
    assert r["pool_positions_after_row_D_fixed_terms"] == 1_211_338
    assert r["deficit_mib_row_D"] == 2759.6
    assert ms.compute()["pool_positions"]["after_row_D_fixed_terms"] == 1_211_854  # the pre-Stage-1 arithmetic is unchanged
