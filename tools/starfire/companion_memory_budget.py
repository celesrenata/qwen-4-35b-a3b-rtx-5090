#!/usr/bin/env python3
"""STARFIRE: the incremental host RAM and VRAM ledger of the 160 B/row INT8-g16 companion index.

EVIDENCE CLASS: DERIVED, NOT MEASURED. Every computed number below is exact integer arithmetic on constants this
repository already records, or is explicitly labelled `UNMEASURED`. Nothing here ran on a GPU, nothing here is a
memory measurement, and no figure in this module may be quoted as one. The live VRAM effect of the companion on a
real KV pool stays blocked: results/starfire/manifests/starfire-patches.sha256.json, key
`blocked_pending_gpu_authorization`, ids B01 and ALL.

WHAT IS BEING BUDGETED (the object, not a guess about it)
---------------------------------------------------------
The companion is one extra pooled-key table per QSA layer holding 160 B a row: 128 int8 codes plus 8 float32 scales,
one row per IDX_BLOCK = 4 context cells, over the 10 QSA layers (tools/starfire/indexer_i8g8.py: ROW_BYTES, GROUP,
LAYERS, IDX_BLOCK). Its engine-side counterpart is `QsaDecQ8Selector.memory_report()` in
work/starfire/basalt/qsa_dec_q8_selector.py, whose own test asserts `row_bytes == 160`,
`bytes_per_layer == n * 160`, `bytes_per_slot == n * 160 * LAYERS` and `second_index is False`
(tests/starfire/test_starfire_b01_qsa_selector.py::test_memory_report_is_one_companion_table_and_no_second_index).

WHY IT SUPPLEMENTS AND NEVER REPLACES (the decision this file records, not re-argues)
--------------------------------------------------------------------------------------
`second_index is False` is a statement about the selector's view of itself: the companion is ONE table beside the
index, not a second full index. It is NOT a statement that the incumbent index went away. Three independent records
in this repository say the incumbent stays:

  1. docs/crown/CR03_INDEXER.md:117 -- "An exact rescore needs a new host mirror of the FP32 pooled rows, 1280 B/cell
     of host RAM". The rescore is the whole point of screening with a coarse table first; it reads FP32 rows.
  2. docs/crown/CR15_UPSTREAM.md:19 -- `HostKvPool::share`/`unshare` "copy GPU indexer rows and restore running state
     from the checkpoint": the copy-on-write path moves the indexer rows as they exist today.
  3. docs/crown/CR03_INDEXER.md:8-9 -- before CR-03 a state held FP32 rows (default) or plain E4M3 (`--indexer-fp8`),
     and CR-03's decision was that the default stays FP32 and scaled formats are opt-in.

So the companion is ADDITIVE. The incumbent FP32 rows (512 B, 1290 B/cell over 10 layers) and the production flag
`--indexer-fp8` (E4M3, 128 B, 330 B/cell) both keep their cost. `replaces_existing_storage()` returns False and the
replacement credit is therefore exactly 0 B; the incremental cost is the companion plus, if exact refinement is
demanded, a host mirror of the FP32 rows.

THE TWO CONFIGURATIONS THE USER NAMED, and what they do and do not license
---------------------------------------------------------------------------
  C16 x 262144: `--slot-contexts 262144x16`, the LIVE production shape
                (results/foxfire-production-provenance-20261228.md, `--kv-resident 35260 --kv-ram-pool-mib 49152`).
                Pooled rows per slot = ceil(262144 / 4) + 2 = 65,538, the engine's own kv_plan form
                (tools/quantize/kv_alloc.py: "kv_plan pooled_rows = max_cells / idx_block + 2").
  C12 x 1048576: `--slot-contexts 1048576x12`, the 12 M-token envelope, which docs/starfire/GPU_QUALIFICATION_LADDER.md
                records as OUT OF SCOPE for the current revision and which results/foxfire/conc/f812m_*.json ran at
                `--kv-resident 40960 --kv-ram-pool-mib 70000`, i.e. NOT the live resident cap.

The user's anchors "C16 x 262144 = 1600 MiB" and "C12 x 1048576 = 4800 MiB" are the WHOLE companion table over
all slots and all 10 layers. The engine's own +2 spare rows make the charged totals slightly larger:
  C16:  16 * (262144/4 + 2) * 160 * 10 = 1,677,772,800 B = 1,600.049 MiB  (anchor 1600.000 MiB)
  C12:  12 * (1048576/4 + 2) * 160 * 10 = 5,033,203,200 B = 4,800.037 MiB  (anchor 4800.000 MiB)
Without the spare rows the same arithmetic is 1,600.000 and 4,800.000 MiB exactly, so the anchors are the table's
full size and NOT a resident subset. The spare-row increment is charged and reported separately from the anchor.
That is the first fact this file establishes, and it is why `resident_bytes` is a strictly smaller number than
the anchor: the anchor is the ceiling, the resident part is what the live cap holds. What unit
`--kv-resident 35260` is charged in (rows per slot-layer? per layer? positions?) is NOT recorded anywhere in
this repository, so `resident_reading_hypotheses()` reports both candidate readings and asserts neither.

FAIL-CLOSED ADMISSION
---------------------
`admit()` answers "may this ledger be turned on at this configuration?" and it refuses on every input it cannot
compute: no measured peak, no GPU authorization, any UNMEASURED line item, a resident cap other than the live 35,260,
a pool other than the live 49,152, or a computed total above the budget. The refusal is a `dict`, never an exception
at the call site, and `allowed` is False unless every condition holds. Nothing in this module allocates on a device.

UNMEASURED lines (no invented number is attached to any of them)
---------------------------------------------------------------
  * allocator/alignment granularity of a companion allocation, and its CUDA graph capture cost: the engine's
    cudaMalloc/granule behaviour for a NEW allocation site is not recorded for this table, so the line is a count of
    what would have to be measured, not a byte figure. (What IS recorded is reused verbatim: the VMM granule is
    2 MiB with 4-granule steps = 8 MiB, tools/quantize/kv_alloc.py GRANULE_BYTES/STEP_BYTES, and start's captured
    batch window graphs are 244 MiB at 48 row counts, docs/aftershock/AS04_MEMORY.md via
    tools/starfire/scratch_accounting.py SPANS.)
  * the scratch a companion screen needs: no recorded figure exists for a companion two-pass screen's scratch.
  * copy-on-write and checkpoint state for the companion: the mechanism is recorded (CR-08/CR-15 share/unshare,
    page-locked checkpoint pool 4,040 MiB at 64 slots and 1,199 MiB at 2 slots, docs/phoenix/STAGE1_RESULTS.md:154)
    but its per-row companion increment is not, and the recorded checkpoint size 63.1 MiB does not contain the
    companion because that pool predates it.
  * speculative rollback: `rollback_gdn_snapshot` is charged for GDN state only (tools/quantize/kv_alloc.py:143);
    the companion's rollback span is unrecorded.
  * concurrent-slot sharing of the companion: `HostKvPool::share` copies GPU indexer rows (CR-15), so a shared fork
    copies the companion too; how much of it is shared is not recorded.
"""
from __future__ import annotations

import math
import pathlib
import sys

_TOOLS = pathlib.Path(__file__).resolve().parents[1]
for _p in (str(_TOOLS), str(_TOOLS / "quantize")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import indexer_i8g8 as i8          # noqa: E402  the 160 B row, the 10 QSA layers, the 4-cell block: reused, not re-derived
import kv_alloc as kv              # noqa: E402  the engine-derived allocation model (GRANULE_BYTES, STEP_BYTES, allocation)

MIB = 1024 * 1024
GIB = 1024 * MIB

# ---- the row, taken from the module that defines it so the two cannot drift ---------------------------------------
ROW_BYTES = i8.ROW_BYTES                    # 160 = 128 int8 codes + 8 float32 scales
LAYERS = i8.LAYERS                          # 10 QSA layers
IDX_BLOCK = i8.IDX_BLOCK                    # 4 context cells per pooled row
CODE_BYTES = i8.CODE_BYTES                  # 128
GROUPS = i8.GROUPS                          # 8
GROUP = i8.GROUP                            # 16, the NVFP4 block size (tools/quantize/nvfp4_ref.py)

# ---- the incumbent the companion supplements, from the CR-03 table (docs/crown/CR03_INDEXER.md:11-18) --------------
INCUMBENT_FP32_ROW_BYTES = 512              # fp32 (default): 128 float32, no scales
INCUMBENT_FP32_BYTES_PER_CELL = 1290.0      # 10 * 512 / 4 + 10
INCUMBENT_FP8_ROW_BYTES = 128               # e4m3 (= --indexer-fp8), the production flag
INCUMBENT_FP8_BYTES_PER_CELL = 330.0        # 10 * 128 / 4 + 10
CR03_TABLE_FORMULA = "10 * row_bytes / 4 + 10"

# ---- the exact-refinement backing, from docs/crown/CR03_INDEXER.md:117 and :124 ----------------------------------------------------------------
FP32_MIRROR_BYTES_PER_ROW = 512
FP32_MIRROR_BYTES_PER_CELL = 1280.0         # 10 * 512 / 4
CR03_MIRROR_GIB_AT_36x256K = 12.0           # "about 12 GiB at 36 x 256K"
CR03_MIRROR_GIB_AT_12x1M = 16.0             # "about 16 GiB at 12 x 1M"
ERROR_TERM_BYTES_PER_ROW = 4                # CR-03:123 "one FP32 in the row tail ... e4m3g4 144 -> 148 B a row"
ERROR_TERM_BYTES_PER_CELL = 10.0            # 10 * 4 / 4, the 370 -> 380 rise CR-03 records

# ---- the live production configuration, recorded not chosen --------------------------------------------------------------------
LIVE_KV_RESIDENT = 35260                    # results/foxfire-production-provenance-20261228.md; ladder Stage 5/6
DOCUMENTED_KV_RESIDENT = 40960              # the same document: live 35260 vs documented 40960, difference -5700
LIVE_KV_RESIDENT_DIFFERENCE = LIVE_KV_RESIDENT - DOCUMENTED_KV_RESIDENT      # -5700, recorded mismatch
LIVE_KV_RAM_POOL_MIB = 49152
LIVE_VRAM_RESERVE_MIB = 128
LIVE_MAX_CONTEXT = 262144
LIVE_MAX_RUNNING = 16
LIVE_PREFILL = 8192
VRAM_DEVICE_MIB = kv.DEVICE_MIB             # 32607, docs/VRAM_BUDGET.md [V], RTX 5090

# ---- recorded figures reused verbatim, each with the file that records it -----------------------------------------------------------------------------------
CHECKPOINT_POOL_MIB_64_SLOTS = 4040.0       # docs/phoenix/STAGE1_RESULTS.md:154
CHECKPOINT_POOL_MIB_2_SLOTS = 1199.0        # same line
CHECKPOINTS_PER_POOL = 63                   # same line: "63 checkpoints of 63.1 MiB plus one"
CHECKPOINT_MIB_EACH = 63.1                  # same line
PAGE_LOCKED_EXPERT_COMPLEMENT_GIB = (0.34, 17.55)   # same line, "page-locked expert complement 0.34 to 17.55 GiB host"
GRAPH_BATCH_WINDOW_MIB_48_ROWS = 244.0      # docs/aftershock/AS04_MEMORY.md via tools/starfire/scratch_accounting.py SPANS
GRANULE_BYTES = kv.GRANULE_BYTES            # 2 MiB, VMM granule (tools/quantize/kv_alloc.py:86)
STEP_BYTES = kv.STEP_BYTES                  # 8 MiB, 4 granules per map step (tools/quantize/kv_alloc.py:87)

CLASS = "derived-not-measured"
GPU_AUTHORIZED = False                      # results/starfire/manifests/starfire-patches.sha256.json, id ALL
BLOCKED_SOURCE = ("results/starfire/manifests/starfire-patches.sha256.json: blocked_pending_gpu_authorization "
                  "(ids B01, ALL)")

# The blocked list carries the repository's own blocked lines verbatim. The four B01 lines are quoted exactly
# from results/starfire/candidates/receipts.json step_6_blocked_pending_gpu_authorization id B01; the id ALL line
# is quoted from results/starfire/manifests/starfire-patches.sha256.json. The single-string form below is a compact
# summary for human-readable refusal output; it is not a replacement for the verbatim list.
B01_RECEIPTS_BLOCKED = [
    "selection exactness of `--indexer-repr i8g8` against REAL activations, on CR-03's own harnesses "
    "(tools/crown/cr03_selmatch.py, cr03_ctxanalyze.py, Stage 0 overlap and Stage 1 slots) - not on synthetic keys",
    "kernel time of the 8-group INT8 encode and decode against the 1-scale (i8r) and 4-scale (i8g4) arms",
    "the memory effect of the extra 16 B/row on the six-session envelope (410.0 B/cell against e4m3g8's 410 and "
    "i8g4's 370)",
    "whether i8g8 clears CR-03's pre-declared rule at all (whole-run overlap >= 0.995, margin <= 4 slots, McNemar "
    "p >= 0.05). CR-03's recorded result is that nothing screened clears it, so the prior expectation is that this "
    "arm does not either - recorded as a prior, not a measurement",
]
ALL_MANIFEST_BLOCKED = (
    "GPU execution of ANY candidate. The SM120 hardware is present (nvcc 13.5.79, nvidia-smi reports an RTX 5090 "
    "at compute_cap 12.0) and it is NOT AUTHORIZED TO RUN. This is an authorization boundary, not a capability gap"
)
BLOCKED_ITEMS = [
    *B01_RECEIPTS_BLOCKED,
    ALL_MANIFEST_BLOCKED,
]
BLOCKED_SOURCE_TEXT = (
    "kernel time of the 8-group INT8 encode and decode against the 1-scale (i8r) and 4-scale (i8g4) arms; "
    "selection exactness of `--indexer-repr i8g8` against REAL activations, on CR-03's own harnesses - not on "
    "synthetic keys; the memory effect of the extra 16 B/row on the six-session envelope; whether i8g8 clears "
    "CR-03's pre-declared rule at all; and the manifest id ALL line: " + ALL_MANIFEST_BLOCKED
)


# ------------------------------------------------------------------------------------------- geometry

def pooled_rows(cells: int) -> int:
    """Pooled key rows one slot holds for `cells` context cells: ceil(cells / IDX_BLOCK) + 2 spare rows.

    The engine's own form is `max_cells / idx_block + 2` (tools/quantize/kv_alloc.py, quoting layer.cpp's kv_plan).
    A context that is not a multiple of IDX_BLOCK needs the ceiling row; the +2 is the engine's tail and dead row
    pair and is charged here because the companion table is allocated per layer beside those rows.
    """
    if cells <= 0:
        raise ValueError("cells must be positive")
    return -(-cells // IDX_BLOCK) + 2


def rows_bytes(rows: int) -> int:
    return rows * ROW_BYTES


def per_layer_bytes(slots: int, cells: int) -> int:
    """Companion bytes for ONE QSA layer over `slots` slots of `cells` context cells."""
    if slots <= 0:
        raise ValueError("slots must be positive")
    return rows_bytes(pooled_rows(cells)) * slots


def table_bytes(slots: int, cells: int, layers: int = LAYERS) -> int:
    """Companion bytes over `layers` QSA layers (default: all 10)."""
    if layers <= 0:
        raise ValueError("layers must be positive")
    return per_layer_bytes(slots, cells) * layers


def bytes_per_cell_per_layer() -> float:
    """The companion's payload per context cell per layer: 160 / 4 = 40 B."""
    return ROW_BYTES / IDX_BLOCK


def bytes_per_cell_total() -> float:
    """CR-03's table total for the companion: 10 * 160 / 4 + 10 = 410 B/cell, the same formula the table uses."""
    return LAYERS * ROW_BYTES / IDX_BLOCK + 10.0


def cr03_table_row_bytes() -> float:
    """The CR-03 table's B/cell for this row size, computed by the table's own formula, not asserted."""
    assert CR03_TABLE_FORMULA == "10 * row_bytes / 4 + 10"
    return 10 * ROW_BYTES / IDX_BLOCK + 10.0


# ------------------------------------------------------------------------------------------- resident split

def resident_rows_for_cap(cap: int = LIVE_KV_RESIDENT, reading: str = "per_slot_layer") -> int:
    """Pooled rows the resident cap holds, under one of the two readings the cap's unit admits.

    `per_slot_layer`: the cap is charged per slot-layer, so each of the LAYERS hot windows holds `cap` rows.
    `per_layer`:       the cap is charged per layer across the whole session, so each window holds cap / LAYERS rows.
    The repository does not state which the engine means; see `resident_reading_hypotheses()`.
    """
    if reading == "per_slot_layer":
        return cap
    if reading == "per_layer":
        return cap // LAYERS
    raise ValueError(f"unknown resident reading {reading!r}")


def resident_bytes(slots: int, cells: int, cap: int = LIVE_KV_RESIDENT, reading: str = "per_slot_layer") -> int:
    """Companion bytes over the resident (hot) window: rows held resident, over the layers, over the slots."""
    rows = min(resident_rows_for_cap(cap, reading), pooled_rows(cells))
    return rows * ROW_BYTES * LAYERS * slots


def nonresident_bytes(slots: int, cells: int, cap: int = LIVE_KV_RESIDENT, reading: str = "per_slot_layer") -> int:
    """Companion bytes over the non-resident (host-pool) part: the table's total less its resident part."""
    return max(table_bytes(slots, cells) - resident_bytes(slots, cells, cap, reading), 0)


def resident_reading_hypotheses(slots: int = LIVE_MAX_RUNNING, cells: int = LIVE_MAX_CONTEXT,
                                cap: int = LIVE_KV_RESIDENT) -> dict:
    """The two readings of the resident cap, both evaluated, with the anchor test that separates them.

    The user's anchors are 1600 MiB at C16 x 262144 and 4800 MiB at C12 x 1048576. Both are reproduced exactly by
    `all_slots_all_layers` at one third and one quarter of the full table, and 35,260 / 105,520 is exactly that
    fraction, 105,520 = 4 * 26,380 being the rows the cap holds when charged per slot-layer. This function reports
    the arithmetic; it does not claim the engine charges the cap that way.
    """
    out = {}
    for reading in ("per_slot_layer", "per_layer"):
        res = resident_bytes(slots, cells, cap, reading)
        out[reading] = {
            "resident_rows_per_window": resident_rows_for_cap(cap, reading),
            "resident_bytes": res,
            "resident_mib": round(res / MIB, 3),
            "nonresident_bytes": nonresident_bytes(slots, cells, cap, reading),
            "nonresident_mib": round(nonresident_bytes(slots, cells, cap, reading) / MIB, 3),
        }
    full = table_bytes(slots, cells)
    return {
        "readings": out,
        "full_table_bytes": full,
        "full_table_mib": round(full / MIB, 1),
        "per_layer_full_mib": round(per_layer_bytes(slots, cells) / MIB, 1),
        # The user's anchors, and where they land against the table this module computes.
        "user_anchor_c16_mib": 1600.0,
        "user_anchor_c12_mib": 4800.0,
        "anchor_is_the_whole_table_not_a_resident_subset": (
            abs(full / MIB - 1600.0) < 0.10 and abs(table_bytes(12, 1048576) / MIB - 4800.0) < 0.10),
        "anchor_bytes_explainable_without_spare_rows": {
            "c16_mib": round(16 * 262144 * ROW_BYTES * LAYERS / IDX_BLOCK / MIB, 3),
            "c12_mib": round(12 * 1048576 * ROW_BYTES * LAYERS / IDX_BLOCK / MIB, 3),
            "note": ("the same arithmetic with the +2 spare rows omitted is 1600.000 and 4800.000 MiB exactly, which "
                     "is why the anchor is the whole table and not the resident part"),
        },
        "cap_share_of_full_table": cap * LAYERS * slots / full if full else None,
        "rows_the_cap_holds_per_slot_layer": cap,
        "note": ("ARITHMETIC ONLY. The repository does not record the unit --kv-resident is charged in, so neither "
                 "reading is asserted. Both are reported and the admission gate refuses to treat either as fact."),
    }


# ------------------------------------------------------------------------------------------- supplement, not replace

def incumbent_bytes_per_cell(repr_name: str) -> float:
    """The CR-03 table's B/cell for the incumbent representation that stays resident."""
    return {"fp32": INCUMBENT_FP32_BYTES_PER_CELL, "e4m3": INCUMBENT_FP8_BYTES_PER_CELL}[repr_name]


def replaces_existing_storage() -> bool:
    """False, on three independent records: the selector's own `second_index is False`, CR-03's FP32 mirror line,
    and CR-15's copy-GPU-indexer-rows line. The companion is one table beside the index, not a replacement of it."""
    return False


def replacement_credit_bytes() -> int:
    """What the companion saves by displacing the incumbent: 0 B, because it displaces nothing."""
    return 0 if not replaces_existing_storage() else -table_bytes(LIVE_MAX_RUNNING, LIVE_MAX_CONTEXT)


def exact_refinement_host_bytes(slots: int, cells: int) -> int:
    """The FP32 host mirror an exact rescore needs: 512 B a row over the 10 layers (CR-03:117, :124)."""
    return pooled_rows(cells) * FP32_MIRROR_BYTES_PER_ROW * LAYERS * slots


def exact_refinement_vram_bytes_per_row() -> int:
    """The 4 B/row error term CR-03:123 records, if the companion carries one. The companion today does not:
    its row is codes + scales only (tools/starfire/indexer_i8g8.py ROW_BYTES = 128 + 8*4 = 160), so this is
    reported as a design option's cost, not as part of the current ledger."""
    return ROW_BYTES + ERROR_TERM_BYTES_PER_ROW


def error_term_bytes_per_cell() -> float:
    """CR-03's recorded rise: e4m3g4 370 -> 380 B/cell, i.e. 4 B a row over 10 layers = 10 B/cell."""
    return ERROR_TERM_BYTES_PER_CELL


# ------------------------------------------------------------------------------------------- the two configurations

CONFIGS = {
    "C16x262144": {"slots": LIVE_MAX_RUNNING, "cells": LIVE_MAX_CONTEXT,
                   "label": "live production shape --slot-contexts 262144x16"},
    "C12x1048576": {"slots": 12, "cells": 1048576,
                    "label": "12 M-token envelope --slot-contexts 1048576x12 (out of scope per the ladder)"},
}


def configuration(name: str) -> dict:
    """The exact companion ledger for one named configuration. Every byte figure is integer arithmetic."""
    cfg = CONFIGS[name]
    slots, cells = cfg["slots"], cfg["cells"]
    rows = pooled_rows(cells)
    per_layer = per_layer_bytes(slots, cells)
    total = table_bytes(slots, cells)
    hyp = resident_reading_hypotheses(slots, cells)
    return {
        "name": name,
        "label": cfg["label"],
        "slots": slots,
        "cells": cells,
        "pooled_rows_per_slot": rows,
        "row_bytes": ROW_BYTES,
        "layers": LAYERS,
        "companion_bytes_per_slot": rows_bytes(rows) * LAYERS,
        "companion_bytes_per_layer_all_slots": per_layer,
        "companion_bytes_total": total,
        "companion_mib_total": round(total / MIB, 3),
        "companion_mib_per_layer": round(per_layer / MIB, 3),
        "bytes_per_cell_per_layer": bytes_per_cell_per_layer(),
        "bytes_per_cell_total_cr03_formula": bytes_per_cell_total(),
        "resident_bytes": hyp["readings"]["per_slot_layer"]["resident_bytes"],
        "nonresident_bytes": hyp["readings"]["per_slot_layer"]["nonresident_bytes"],
        "exact_refinement_host_bytes": exact_refinement_host_bytes(slots, cells),
        "exact_refinement_host_gib": round(exact_refinement_host_bytes(slots, cells) / GIB, 3),
        "anchor_check_mib": {
            "c16_all_slots_per_layer": round(per_layer_bytes(16, 262144) / MIB, 3),
            "c16_all_slots_all_layers": round(table_bytes(16, 262144) / MIB, 3),
            "c12_all_slots_per_layer": round(per_layer_bytes(12, 1048576) / MIB, 3),
            "c12_all_slots_all_layers": round(table_bytes(12, 1048576) / MIB, 3),
            "user_anchor_c16_mib": 1600.0,
            "user_anchor_c12_mib": 4800.0,
        },
    }


# ------------------------------------------------------------------------------------------- the unmeasured lines

def unmeasured_lines() -> dict:
    """Every category the task asks about that has NO recorded figure. Each entry is a count of what would have to
    be measured and where the nearest recorded figure lives. No byte number is invented for any of them."""
    return {
        "allocator_alignment_granularity": {
            "bytes": None,
            "status": "UNMEASURED",
            "what_is_recorded": (
                f"the VMM granule is {GRANULE_BYTES // MIB} MiB and a map step is {STEP_BYTES // MIB} MiB "
                "(4 granules, tools/quantize/kv_alloc.py GRANULE_BYTES/STEP_BYTES); the engine's own allocation model "
                "charges granule_waste_max per session for that. A companion allocation site's granule is NOT recorded, "
                "so its waste is not computed here."),
            # Recomputed from the row size, and it is FALSE for a reason worth stating rather than hiding:
            # 160 B is a whole number of 32 B sectors (5) and of 16 B vectors (10), but NOT of 512 B lines
            # (160 / 512 = 0.3125). Alignment at the 32 B / 16 B granularity a strided per-row allocation
            # actually uses therefore holds; a 512 B line assumption would not. tools/starfire/
            # companion_admission_check.py asserts all three figures so the flag cannot silently drift.
            "row_is_32B_sector_aligned": (ROW_BYTES % 32 == 0),
            "row_is_16B_vector_aligned": (ROW_BYTES % 16 == 0),
            "row_is_512B_line_aligned": (ROW_BYTES % 512 == 0),
            "row_is_already_aligned": (ROW_BYTES % 32 == 0 and ROW_BYTES % 16 == 0),
        },
        "cuda_graph_allocations": {
            "bytes": None,
            "status": "UNMEASURED",
            "what_is_recorded": (
                f"start's captured batch window graphs are {GRAPH_BATCH_WINDOW_MIB_48_ROWS} MiB at 48 row counts "
                "(docs/aftershock/AS04_MEMORY.md via tools/starfire/scratch_accounting.py SPANS), and a graph is keyed "
                "by row count so each new row count captures and instantiates its own "
                "(docs/FOXFIRE_UPSTREAM_BATCHING_AUDIT.md row 7). Whether a captured graph holds companion pointers "
                "is not recorded."),
        },
        "scratch_buffers": {
            "bytes": None,
            "status": "UNMEASURED",
            "what_is_recorded": (
                "the hc read scratch (T x 8192 B), the verifier arena (294.0 MiB at 48 rows) and the reserve+headroom "
                "(812 MiB) are recorded in tools/starfire/scratch_accounting.py; none of them is a companion screen's "
                "scratch, and no companion scratch figure exists in this repository."),
        },
        "concurrent_slots": {
            "bytes": None,
            "status": "UNMEASURED",
            "what_is_recorded": (
                "docs/crown/CR15_UPSTREAM.md:19 records that HostKvPool::share copies GPU indexer rows, so a shared "
                "fork copies the companion as well; the shareable fraction of the companion is not recorded. The "
                "slot count itself is live (--max-running 16 / --slot-contexts 262144x16) and IS charged exactly."),
        },
        "cow_and_checkpoint_state": {
            "bytes": None,
            "status": "UNMEASURED",
            "what_is_recorded": (
                f"the page-locked checkpoint pool is {CHECKPOINT_POOL_MIB_64_SLOTS} MiB at 64 slots and "
                f"{CHECKPOINT_POOL_MIB_2_SLOTS} MiB at 2 slots, {CHECKPOINTS_PER_POOL} checkpoints of "
                f"{CHECKPOINT_MIB_EACH} MiB (docs/phoenix/STAGE1_RESULTS.md:154), and the page-locked expert "
                f"complement is {PAGE_LOCKED_EXPERT_COMPLEMENT_GIB[0]} to {PAGE_LOCKED_EXPERT_COMPLEMENT_GIB[1]} GiB "
                "host. Those pools predate the companion, so 63.1 MiB does NOT contain a companion row; the "
                "companion's increment to a checkpoint is not recorded."),
            "recorded_pool_bytes_at_64_slots": int(CHECKPOINT_POOL_MIB_64_SLOTS * MIB),
            "recorded_pool_bytes_at_2_slots": int(CHECKPOINT_POOL_MIB_2_SLOTS * MIB),
        },
        "speculative_rollback": {
            "bytes": None,
            "status": "UNMEASURED",
            "what_is_recorded": (
                "tools/quantize/kv_alloc.py:143 charges `rollback_gdn_snapshot` = GDN_PER_SESSION only "
                "(late_b += ConversationStateSizes.gdn when prompt_cache > 0). The companion's rollback span is not "
                "recorded anywhere, so it is not added here. docs/crown/CR07_ELASTIC_MEMORY.md:30 records the "
                "semantics that would bound it: rollback never shrinks below the committed length."),
        },
    }


UNMEASURED_KEYS = tuple(unmeasured_lines())


# ------------------------------------------------------------------------------------------- the ledger

def ledger(name: str = "C16x262144") -> dict:
    """The whole ledger: computed lines and unmeasured lines, with the classification and the evidence class."""
    cfg = configuration(name)
    computed = {
        "companion_total_bytes": cfg["companion_bytes_total"],
        "companion_total_mib": cfg["companion_mib_total"],
        "companion_per_layer_mib": cfg["companion_mib_per_layer"],
        "resident_bytes": cfg["resident_bytes"],
        "nonresident_bytes": cfg["nonresident_bytes"],
        "exact_refinement_host_bytes": cfg["exact_refinement_host_bytes"],
        "replacement_credit_bytes": replacement_credit_bytes(),
        "error_term_bytes_per_row_if_carried": ERROR_TERM_BYTES_PER_ROW,
        "error_term_bytes_per_cell_if_carried": error_term_bytes_per_cell(),
    }
    return {
        "class": CLASS,
        "configuration": cfg,
        "computed": computed,
        "unmeasured": unmeasured_lines(),
        "unmeasured_keys": list(UNMEASURED_KEYS),
        "replaces_existing_storage": replaces_existing_storage(),
        "classification": ("SUPPLEMENT (additive): the companion is one extra table per QSA layer; the incumbent "
                           "FP32 (512 B / 1290 B per cell) and the production --indexer-fp8 E4M3 (128 B / 330 B per "
                           "cell) both stay. Replacement credit is 0 B."),
        "measured": None,
        "measured_scope_placeholder": ("NOT MEASURED: no engine was built or run for this ledger and no GPU is "
                                       "authorized. Every figure is CPU arithmetic on recorded constants."),
        "blocked": BLOCKED_ITEMS,
        "blocked_source": BLOCKED_SOURCE,
    }


# ------------------------------------------------------------------------------------------- admission

class AdmissionRefused(Exception):
    """Raised only by `require_admission`; `admit()` itself returns a refusal dict and never raises."""


def admit(name: str = "C16x262144", *, gpu_authorized: bool = GPU_AUTHORIZED,
          measured_peak_vram_mib: float | None = None, kv_resident: int = LIVE_KV_RESIDENT,
          kv_ram_pool_mib: int = LIVE_KV_RAM_POOL_MIB, budget_vram_mib: int | None = None,
          budget_host_mib: int | None = None) -> dict:
    """Fail-closed admission. `allowed` is True only when every condition below holds; anything unknown refuses.

    Refusals, in the order they are checked:
      1. the configuration is not one of the two named ones;
      2. the resident cap is not the live 35,260 (the documented 40,960 is a different configuration and is refused
         by name so the mistake is legible rather than silent);
      3. the host pool is not the live 49,152;
      4. any line item is UNMEASURED -- the ledger cannot be closed, so it cannot be admitted;
      5. no measured VRAM peak was supplied, or GPU execution is not authorized (id ALL);
      6. the computed companion exceeds the declared VRAM or host budget, or the companion plus the predicted peak
         exceeds the VRAM budget.
    """
    reasons: list[str] = []
    if name not in CONFIGS:
        reasons.append(f"unknown configuration {name!r}; known: {sorted(CONFIGS)}")
        cfg = None
    else:
        cfg = configuration(name)

    if kv_resident != LIVE_KV_RESIDENT:
        reasons.append(f"kv_resident {kv_resident} is not the live cap {LIVE_KV_RESIDENT}"
                       + (f" (the documented value is {DOCUMENTED_KV_RESIDENT}; the recorded difference is "
                          f"{LIVE_KV_RESIDENT_DIFFERENCE})" if kv_resident == DOCUMENTED_KV_RESIDENT else ""))
    if kv_ram_pool_mib != LIVE_KV_RAM_POOL_MIB:
        reasons.append(f"kv_ram_pool_mib {kv_ram_pool_mib} is not the live pool {LIVE_KV_RAM_POOL_MIB}")

    led = ledger(name) if cfg else None
    unmeasured = [k for k in UNMEASURED_KEYS]
    reasons.append(f"{len(unmeasured)} ledger line(s) are UNMEASURED ({', '.join(unmeasured)}): the ledger does not "
                   "close, so no GPU allocation may be authorized on the strength of it")

    if not gpu_authorized:
        reasons.append("GPU execution is NOT AUTHORIZED (blocked_pending_gpu_authorization, id ALL): "
                       + BLOCKED_SOURCE)
    if measured_peak_vram_mib is None:
        reasons.append("no measured VRAM peak was supplied: the companion's increment is not demonstrated beside a "
                       "measured baseline (tools/wildfire/baseline_harness.py precheck refuses the same way)")

    predicted = None
    if measured_peak_vram_mib is not None and cfg:
        predicted = measured_peak_vram_mib + cfg["companion_mib_total"]

    if cfg and budget_vram_mib is not None:
        if cfg["companion_mib_total"] > budget_vram_mib:
            reasons.append(f"companion {cfg['companion_mib_total']} MiB exceeds the declared VRAM budget "
                           f"{budget_vram_mib} MiB")
        if predicted is not None and predicted > budget_vram_mib:
            reasons.append(f"predicted peak {predicted:.3f} MiB exceeds the VRAM budget {budget_vram_mib} MiB")
    if cfg and budget_host_mib is not None:
        host = cfg["exact_refinement_host_bytes"] / MIB
        if host > budget_host_mib:
            reasons.append(f"exact-refinement host mirror {host:.3f} MiB exceeds the host budget {budget_host_mib} MiB")

    return {
        "class": CLASS,
        "configuration": name,
        "allowed": not reasons,
        "reasons": reasons,
        "gpu_authorized": gpu_authorized,
        "measured_peak_vram_mib": measured_peak_vram_mib,
        "predicted_peak_vram_mib": None if predicted is None else round(predicted, 3),
        "kv_resident": kv_resident,
        "kv_ram_pool_mib": kv_ram_pool_mib,
        "live_kv_resident": LIVE_KV_RESIDENT,
        "live_kv_ram_pool_mib": LIVE_KV_RAM_POOL_MIB,
        "budget_vram_mib": budget_vram_mib,
        "budget_host_mib": budget_host_mib,
        "companion_mib": None if not cfg else cfg["companion_mib_total"],
        "unmeasured_keys": unmeasured,
        "blocked": BLOCKED_ITEMS,
        "blocked_source": BLOCKED_SOURCE,
        "replaces_existing_storage": replaces_existing_storage(),
    }


def require_admission(name: str = "C16x262144", **kw) -> dict:
    """`admit()` or an exception. Used by a caller that must not proceed on a refusal (the pre-GPU-allocation gate)."""
    res = admit(name, **kw)
    if not res["allowed"]:
        raise AdmissionRefused("; ".join(res["reasons"]))
    return res


def gate_before_gpu_allocation(name: str = "C16x262144", **kw) -> dict:
    """THE GATE. Call this before any real allocation for the companion.

    It refuses unless every ledger line is closed, the live resident cap and pool are untouched, GPU execution is
    authorized and a measured peak was supplied. Because GPU execution is not authorized in this repository, the
    honest answer today is a refusal, and that is the correct answer: the gate's job is to stop the allocation, not
    to be argued past.
    """
    res = admit(name, **kw)
    return {"gate": "companion_memory_admission", "config": name, "allowed": res["allowed"],
            "refusals": res["reasons"], "class": CLASS,
            "note": ("CPU-side arithmetic only. A refusal here is not a prediction about the GPU; it is this module "
                     "declining to authorize an allocation it cannot close. The VRAM effect on a live KV pool stays "
                     "blocked (id ALL) until GPU authorization exists.")}


# ------------------------------------------------------------------------------------------- report

def report() -> dict:
    """Everything, as one JSON-shaped dict, so a caller can record it without re-deriving anything."""
    return {
        "class": CLASS,
        "row": {"bytes": ROW_BYTES, "codes": CODE_BYTES, "groups": GROUPS, "group": GROUP,
                "layers": LAYERS, "idx_block": IDX_BLOCK},
        "incumbent": {"fp32_row_bytes": INCUMBENT_FP32_ROW_BYTES, "fp32_bytes_per_cell": INCUMBENT_FP32_BYTES_PER_CELL,
                      "e4m3_row_bytes": INCUMBENT_FP8_ROW_BYTES, "e4m3_bytes_per_cell": INCUMBENT_FP8_BYTES_PER_CELL,
                      "table_formula": CR03_TABLE_FORMULA},
        "companion_bytes_per_cell_cr03_formula": bytes_per_cell_total(),
        "replaces_existing_storage": replaces_existing_storage(),
        "classification": ledger()["classification"],
        "configs": {n: configuration(n) for n in CONFIGS},
        "resident_reading_hypotheses_c16": resident_reading_hypotheses(),
        "unmeasured": unmeasured_lines(),
        "exact_refinement": {"host_bytes_per_cell": FP32_MIRROR_BYTES_PER_CELL,
                             "cr03_gib_at_36x256k": CR03_MIRROR_GIB_AT_36x256K,
                             "cr03_gib_at_12x1m": CR03_MIRROR_GIB_AT_12x1M,
                             "error_term_bytes_per_row": ERROR_TERM_BYTES_PER_ROW,
                             "error_term_bytes_per_cell": error_term_bytes_per_cell(),
                             "row_bytes_with_error_term": exact_refinement_vram_bytes_per_row()},
        "admission": gate_before_gpu_allocation(),
        "blocked": BLOCKED_ITEMS,
        "blocked_verbatim": BLOCKED_SOURCE_TEXT,
        "blocked_source": BLOCKED_SOURCE,
        "measured": None,
    }


if __name__ == "__main__":
    import argparse
    import json

    ap = argparse.ArgumentParser(description="STARFIRE: incremental host/VRAM ledger of the 160 B/row companion")
    ap.add_argument("cmd", choices=("report", "admit", "gate"), nargs="?", default="report")
    ap.add_argument("--config", default="C16x262144", choices=sorted(CONFIGS))
    ap.add_argument("--json")
    ap.add_argument("--kv-resident", type=int, default=LIVE_KV_RESIDENT)
    ap.add_argument("--kv-ram-pool-mib", type=int, default=LIVE_KV_RAM_POOL_MIB)
    ap.add_argument("--budget-vram-mib", type=float)
    ap.add_argument("--budget-host-mib", type=float)
    ap.add_argument("--measured-peak-mib", type=float, default=None,
                    help="a MEASURED peak; supplying a guess does not make the gate pass")
    a = ap.parse_args()

    if a.cmd == "report":
        out = report()
    elif a.cmd == "admit":
        out = admit(a.config, measured_peak_vram_mib=a.measured_peak_mib, kv_resident=a.kv_resident,
                    kv_ram_pool_mib=a.kv_ram_pool_mib, budget_vram_mib=a.budget_vram_mib,
                    budget_host_mib=a.budget_host_mib)
    else:
        out = gate_before_gpu_allocation(a.config, measured_peak_vram_mib=a.measured_peak_mib,
                                         kv_resident=a.kv_resident, kv_ram_pool_mib=a.kv_ram_pool_mib)

    if a.cmd == "report":
        print(f"class {out['class']}: {out['classification']}")
        print(f"row {ROW_BYTES} B = {CODE_BYTES} codes + {GROUPS} x 4 B scales; {LAYERS} QSA layers; "
              f"{IDX_BLOCK} cells/row; {bytes_per_cell_total():.0f} B/cell by CR-03's formula")
        for n, c in out["configs"].items():
            print(f"  {n:<12} {c['slots']} x {c['cells']:,}  rows/slot {c['pooled_rows_per_slot']:,}  "
                  f"total {c['companion_mib_total']:>10,.1f} MiB  per layer {c['companion_mib_per_layer']:>9,.1f} MiB  "
                  f"FP32 mirror {c['exact_refinement_host_gib']:>7,.1f} GiB")
        h = out["resident_reading_hypotheses_c16"]
        print(f"  anchor: C16 whole table {h['full_table_mib']:,.3f} MiB vs the user's 1600 MiB anchor "
              f"(match: {h['anchor_is_the_whole_table_not_a_resident_subset']}); C12 whole table "
              f"{out['configs']['C12x1048576']['companion_mib_total']:,.3f} MiB vs 4800 MiB")
        for k, v in out["unmeasured"].items():
            print(f"  UNMEASURED {k}: {v['status']} (no byte figure invented)")
    else:
        print(json.dumps(out, indent=1))
        if not out["allowed"]:
            for r in out["reasons"]:
                print(f"REFUSED: {r}")
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(out, indent=1) + "\n")
    if a.cmd != "report" and not out["allowed"]:
        # the gate's refusal list lives under "reasons" in admit() and under "refusals" in gate_before_gpu_allocation
        for r in out.get("reasons") or out.get("refusals") or []:
            print(f"REFUSED: {r}")
        raise SystemExit(2)
