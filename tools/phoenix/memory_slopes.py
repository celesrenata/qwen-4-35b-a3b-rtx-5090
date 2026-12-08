#!/usr/bin/env python3
"""Reproducible arithmetic for the PHOENIX memory model slopes (CPU; no engine). Inputs are [M] numbers cited in CONTEXT_MEMORY_MODEL.md;
unknowns (granule, drafter range count, fixed part at the baseline) stay unknowns until a window measures them.

  memory_slopes.py [--json]
"""
from __future__ import annotations

import argparse
import json

MIB = 1 << 20
FREE_MIB = 10046          # [M] COMBUSTION_CAMPAIGN_R_RESULTS.md, pin 53aa09a6
MAIN_SLOPE = 7310         # [M] OVERDRIVE_CAMPAIGN_O_RESULTS.md section 6
DRAFT_SLOPE = 705         # [M] same
PAGE_TABLE_REMOVED = 11   # [C] 4524b6c0: 10 main + 1 draft
EXTRA_SESSION_FIXED = 66_198_272
BATCH_WINDOWS_MIB = 336 + 24
GRANULE_BOUND_MIB = 120   # [C] 5 sessions x 4 ranges x 6 MiB
SESSIONS, CONTEXT = 6, 262_144
DEMAND = SESSIONS * CONTEXT
FP8_INDEXER_SAVING_PER_POS = 950  # HAWKEYE_ALLOCATION.md: 1,280 B FP32 indexer rows to about 330 B row-scaled FP8
# KV_SIX_AGENT_POOL.md method with the baseline granule bound (CONTEXT_MEMORY_MODEL.md section 5 cross-check) [C]
METHOD2_REQUIRED_B = 13_782_012_864
METHOD2_AVAILABLE_MIB = 10_752.0


def compute() -> dict:
    slope_measured = MAIN_SLOPE + DRAFT_SLOPE
    slope_baseline = slope_measured - PAGE_TABLE_REMOVED
    free_b = FREE_MIB * MIB
    rows = {}
    cum = DEMAND * slope_baseline
    rows["A_slope_x_demand"] = cum
    cum += 5 * EXTRA_SESSION_FIXED
    rows["B_extra_session_fixed"] = cum
    cum += BATCH_WINDOWS_MIB * MIB
    rows["C_batch_windows"] = cum
    cum += GRANULE_BOUND_MIB * MIB
    rows["D_granule_bound"] = cum
    rows_mib = {k: round(v / MIB, 1) for k, v in rows.items()}
    deficits_mib = {k: round((v - free_b) / MIB, 1) for k, v in rows.items()}
    pool_measured = free_b // slope_measured
    pool_baseline = free_b // slope_baseline
    row_d_pool = int((free_b - 5 * EXTRA_SESSION_FIXED - BATCH_WINDOWS_MIB * MIB - GRANULE_BOUND_MIB * MIB) // slope_baseline)
    row_a_pool = free_b // slope_baseline
    fp8_saving = DEMAND * FP8_INDEXER_SAVING_PER_POS
    return {
        "slope_per_position_bytes": {"main": MAIN_SLOPE, "draft": DRAFT_SLOPE, "measured_total": slope_measured, "baseline_total": slope_baseline},
        "pool_positions": {"measured_slope": pool_measured, "baseline_slope": pool_baseline, "after_row_D_fixed_terms": row_d_pool},
        "demand_positions": DEMAND,
        "cumulative_required_mib": rows_mib,
        "deficit_mib": deficits_mib,
        "method2_deficit_mib": round(METHOD2_REQUIRED_B / MIB - METHOD2_AVAILABLE_MIB, 1),
        "deficit_gib_range": [round((METHOD2_REQUIRED_B / MIB - METHOD2_AVAILABLE_MIB) / 1024, 2), round(deficits_mib["D_granule_bound"] / 1024, 2)],
        "hawkeye_fp8_indexer_saving_mib": round(fp8_saving / MIB, 1),
        "revised_slope_model": "bytes(D, S) = fixed_weights_and_runtime[U] + S*66,198,272 + D*slope + granule[U] + batch_windows[U]; slope 8,004 B/position is [C], the rest are unknowns to measure",
        "unknowns": ["free VRAM at the baseline", "fixed runtime allocation", "pool granularity", "batch-window allocation for NVFP4 turns", "drafter range count"],
        "row_a_pool_check": row_a_pool,
    }


# PHOENIX Stage 1 measurements on the RTX 5090 (esnixi), engine 8ca94396 (UP07-R0D 0.7.0). Evidence: docs/phoenix/STAGE1_RESULTS.md.
# Only values that map directly onto a model input are listed. Nothing here replaces the [M] inputs above, which `compute()` keeps
# so the pre-Stage-1 arithmetic stays reproducible; `compute_measured()` recomputes the rows that a Stage 1 number can change.
STAGE1_MEASURED = {
    "extra_session_fixed_bytes": 66_186_752,     # engine `load: kv slot` lines, slots 1..63, 64-slot serve, every pack and KV type run
    "main_fixed_bytes_fp16": 73_591_296,         # M-01/M-06 kv_alloc main_bytes at 1,024 and 32,768 cells (fp16), exact two-point fit
    "main_slope_bytes_fp16": 22_020,             # same fit: 10 x 2,048 + 1,280 indexer + 256 rope + 4 scores, no page-table byte
    "draft_fixed_bytes_fp16": 3_488,             # fp16 fit; 64 B below the model's 3,552 (the NVFP4 point below fits 3,552 exactly)
    "draft_slope_bytes_fp16": 2_176,             # fp16 fit (1,024, 8,192 and 32,768 cells all exact)
    "draft_bytes_nvfp4_at_8192": 5_770_720,      # P-02 `load: kv draft`; with the model's fixed 3,552 B this is exactly 704 B/position (model baseline 704)
    "min_free_mib_zero_context": 11_066,         # S1-01 whole-device minimum free, MTP loaded, 10,240 experts resident, 1,024 ctx
    "reserve_mib": 1_024,
}
def compute_measured() -> dict:
    m = STAGE1_MEASURED
    free_mib = m["min_free_mib_zero_context"] - m["reserve_mib"]   # 10,042; assumes the model's 10,046 MiB is net of the reserve
    free_b = free_mib * MIB
    slope_baseline = MAIN_SLOPE + DRAFT_SLOPE - PAGE_TABLE_REMOVED
    fixed5 = 5 * m["extra_session_fixed_bytes"]
    batch = BATCH_WINDOWS_MIB * MIB
    granule = GRANULE_BOUND_MIB * MIB
    required = DEMAND * slope_baseline + fixed5 + batch + granule
    return {
        "free_after_reserve_mib": free_mib,
        "free_delta_vs_model_mib": free_mib - FREE_MIB,
        "extra_session_fixed_delta_bytes": m["extra_session_fixed_bytes"] - EXTRA_SESSION_FIXED,
        "pool_positions_single_session": free_b // slope_baseline,
        "pool_positions_after_row_D_fixed_terms": int((free_b - fixed5 - batch - granule) // slope_baseline),
        "cumulative_required_mib_row_D": round(required / MIB, 1),
        "deficit_mib_row_D": round((required - free_b) / MIB, 1),
        "kv_fp16_per_position_bytes": {"main": m["main_slope_bytes_fp16"], "draft": m["draft_slope_bytes_fp16"]},
        "still_unmeasured": ["NVFP4 main slope (two-point NVFP4 allocation not run: M-06 ran with --kv fp16)", "pool granularity", "batch-window rows and slot windows in MiB",
                             "128K and 256K contexts (S1-17-128K and S1-17-256K did not run)"],
    }
def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--measured", action="store_true", help="recompute with the Stage 1 measured inputs")
    a = ap.parse_args(argv)
    r = compute_measured() if a.measured else compute()
    print(json.dumps(r, indent=1, sort_keys=True) if a.json else json.dumps(r, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
