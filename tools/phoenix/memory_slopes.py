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
GRANULE_BOUND_MIB = 120   # [E] 5 sessions x 4 ranges x 6 MiB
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


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    r = compute()
    print(json.dumps(r, indent=1, sort_keys=True) if a.json else json.dumps(r, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
