#!/usr/bin/env python3
"""STARFIRE S0.7: per-candidate memory admission for the seven in-scope candidates.

EVIDENCE CLASS: DERIVED, NOT MEASURED -- the same class
[`companion_memory_budget.CLASS`](companion_memory_budget.py) uses. Every byte figure below is integer or float
arithmetic on a constant this repository already records, or is explicitly marked unknown. Nothing here ran on a
GPU, nothing here is a memory measurement, and no figure in this module may be quoted as one.

WHAT THIS MODULE IS, AND WHAT IT IS NOT
---------------------------------------
`companion_memory_budget.admit()` answers "may the B01 companion table be turned ON at this configuration?". It is
keyed on *configuration* only -- its parameters are `name, gpu_authorized, measured_peak_vram_mib, kv_resident,
kv_ram_pool_mib, budget_vram_mib, budget_host_mib` and its `CONFIGS` are `C16x262144` and `C12x1048576` -- and it
has NO candidate dimension. Its verdict is `allowed=false`
(results/starfire/companion/admission.json) and THIS MODULE DOES NOT CHANGE THAT. The B01 companion is out of scope
here and its admission verdict is carried through untouched.

This module answers the different question the S0.7 task asks: **for each in-scope candidate, what memory delta would
this candidate introduce, and is that delta bounded enough that a bounded, measurement-only screening run could be
authorized against it?**

THE ANTI-CIRCULARITY RULE (the whole point of the module)
---------------------------------------------------------
A candidate must NOT be refused merely because a production GPU measurement is missing. If it were, bounded
measurement-only screening would be impossible by construction: the measurement the candidate exists to produce is
the one being demanded as a precondition. So:

  * `REQUIRES_MEASUREMENT` is for a candidate whose analytical UPPER BOUND is established from recorded constants
    but which carries a NAMED measurement gap that bounded screening itself will resolve. The gap is listed with the
    bounded step that would close it. A missing production measurement is never, by itself, the reason.
  * `ELIGIBLE_FOR_BOUNDED_SCREENING` requires all four of: (a) the default-off gate is confirmed, (b) a conservative
    analytical UPPER BOUND exists on EVERY memory dimension, computed from recorded constants and cited, (c) no
    unbounded allocation exists anywhere in the candidate, and (d) that bound fits inside the recorded headroom.
  * `BLOCKED` is for a STRUCTURAL blocker -- the binary is absent, or the allocation the candidate needs does not
    exist in any artifact. It is never used for "we have not measured it yet".
  * `EXCLUDED` is for a candidate deliberately out of this operation's scope.

THE TWO HEADROOM FIGURES THIS MODULE BOUNDS AGAINST (recorded, not chosen)
--------------------------------------------------------------------------
  * `--vram-reserve-mib 128` -- the free VRAM floor the f8h profile keeps, read off
    deploy/foxfire/nixos/foxfire.nix (the flag is "128" on the `f8h-hc16x256k` profile and on every profile in that
    file).
  * the captured batch-window graphs, 244 MiB at 48 row counts --
    [`scratch_accounting.SPANS`](scratch_accounting.py) `batch_window_graphs` = 255,852,544 B, from
    docs/aftershock/AS04_MEMORY.md.

A candidate that changes only the SHAPE of an existing request (a staging depth, a ring depth, a bucket edge, a
host-side bound) does not allocate from either pool; its delta is zero and the headroom test is satisfied
trivially. A candidate that moves a DYNAMIC SHARED-MEMORY request moves occupancy, which is a launch-shape effect
against the device's per-block limit, not a pool allocation -- recorded as such rather than as a VRAM claim.

WHAT IS *NOT* CLAIMED HERE
--------------------------
  * No candidate is admitted to a GPU run. GPU execution of ANY candidate is refused by an authorization boundary
    this module does not touch (results/starfire/manifests/starfire-patches.sha256.json,
    `blocked_pending_gpu_authorization`, ids B01 and ALL). An `ELIGIBLE_FOR_BOUNDED_SCREENING` verdict here is a
    statement about the SIZE AND SHAPE of what would be run, never a licence to run it.
  * No candidate's memory effect is measured. Every unknown is listed under `unknown_or_unverified_allocations`,
    with the formula that would bound it and the bounded step that would resolve it. Nothing unknown is hidden by
    being left out.
  * The B01 companion's own admission is not recomputed, overridden, relaxed or re-derived.
"""
from __future__ import annotations

import math
import pathlib
import sys

_TOOLS = pathlib.Path(__file__).resolve().parents[1]
for _p in (str(_TOOLS), str(_TOOLS / "quantize")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# The model modules, imported so every bound below REUSES a recorded constant instead of re-deriving it. The
# `_S1`/`_S2`/... prefixes are deliberate: `build_records` binds per-candidate locals spelled `s1`, `s2`, ... and a
# module-level name with the same spelling would be shadowed there and read back as a dict.
#
# A recorded document can corroborate a figure or budget a bounded step; it is not an executable memory model.
# S2/S4 cite docs/starfire/GPU_QUALIFICATION_LADDER.md below, without importing that document as a Python module.
import gdn_rec_narrow as _S1             # noqa: E402  S1: the narrow verify MAXT bucketing
import gu_lowm40 as _S3                  # noqa: E402  S3: the NVFP4 low-M gate/up host bound
import hc_rows as _B10                   # noqa: E402  B10: the duplicate BF16 hyper-connection rows
import pair_ring as _S4                  # noqa: E402  S4: the pair tile kernel's weight-ring depth
import qsa_verify_stage as _S2           # noqa: E402  S2: the QSA verify staging depth
import scratch_accounting as _B07        # noqa: E402  B07: the prompt-read span accounting
import companion_memory_budget as cmb    # noqa: E402  B01: the companion ledger (its verdict is read, never changed)
import indexer_i8g8 as i8                # noqa: E402  the companion's row, for B01's own excluded record

MIB = 1024 * 1024

# ------------------------------------------------------------------------------------------- the vocabulary

CLASS = "derived-not-measured"
"""The evidence class of every figure in this module. Never a measurement."""

VERDICT_ELIGIBLE = "ELIGIBLE_FOR_BOUNDED_SCREENING"
VERDICT_MEASURE = "REQUIRES_MEASUREMENT"
VERDICT_BLOCKED = "BLOCKED"
VERDICT_EXCLUDED = "EXCLUDED"
VERDICTS = (VERDICT_ELIGIBLE, VERDICT_MEASURE, VERDICT_BLOCKED, VERDICT_EXCLUDED)

IN_SCOPE = ("S1", "S2", "S3", "S4", "B07", "B10", "AD1")
EXCLUDED = ("B01",)
CANDIDATES = IN_SCOPE + EXCLUDED

DIMENSIONS = (
    "persistent_allocation_delta",
    "temporary_peak_allocation_delta",
    "host_memory_delta",
    "cuda_graph_allocation_implications",
    "per_slot_scaling",
    "concurrency_and_context_constraints",
    "required_baseline_headroom",
    "unknown_or_unverified_allocations",
)

# ------------------------------------------------------------------------------------------- the headroom, recorded

# deploy/foxfire/nixos/foxfire.nix: `--vram-reserve-mib` "128" on the f8h profile (and on every profile in the file).
VRAM_RESERVE_MIB = 128
VRAM_RESERVE_BYTES = VRAM_RESERVE_MIB * MIB
FOXFIRE_NIX = "deploy/foxfire/nixos/foxfire.nix"

# A separately recorded planning/bounded-step source. It corroborates the request sizes and the planned checks;
# its recorded figures are NOT substituted for the executable models' bounds. No import or measurement is implied.
QUALIFICATION_LADDER = "docs/starfire/GPU_QUALIFICATION_LADDER.md"
S2_GRANT_CHECK_CITATION = (
    f"{QUALIFICATION_LADDER}, line 423: S2: `cudaFuncSetAttribute` grant check for the 84,992 B request")
S4_GRANT_CHECK_CITATION = (
    f"{QUALIFICATION_LADDER}, line 427: S4: `cudaFuncSetAttribute` grant checks (75,392 B / 61,568 B)")

# scratch_accounting.SPANS `batch_window_graphs`: the start's captured batch window graphs at 48 row counts.
GRAPH_HEADROOM_MIB = _B07.SPANS[2][1] / MIB          # 244.0
GRAPH_HEADROOM_BYTES = int(_B07.SPANS[2][1])         # 255,852,544
GRAPH_HEADROOM_SOURCE = ("tools/starfire/scratch_accounting.py SPANS['batch_window_graphs'] = "
                         f"{GRAPH_HEADROOM_BYTES} B ({GRAPH_HEADROOM_MIB:.0f} MiB), from docs/aftershock/AS04_MEMORY.md")

# The device's per-SM shared-memory budget is a device property and is NOT recorded in this repository, so no bound
# here is stated against it. What IS recorded is the engine's own opt-in floor and the pair kernel's own cap.
S2_OPT_IN_FLOOR_BYTES = _S2.OPT_IN_FLOOR            # 49152, qsa_dec_attn_body.inc:1136
S4_SMEM_CAP_BYTES = _S4.SMEM_CAP                    # 99 * 1024, dense_tc.cu:1630 / kPairSmemCap


# ------------------------------------------------------------------------------------------- B01 (excluded)


def b01_companion_verdict() -> dict:
    """The companion's admission verdict, READ from the gate, never recomputed and never changed here.

    The gate refuses on six UNMEASURED ledger lines, on the absence of GPU authorization, and on the absence of a
    measured peak. Every one of those reasons is configuration-independent, so none of them is a per-candidate
    statement -- which is exactly why B01's exclusion is recorded here rather than argued.
    """
    gate = cmb.gate_before_gpu_allocation()
    return {
        "candidate": "B01",
        "label": "QSA i8g8 indexer companion (160 B/row pooled-key table)",
        "verdict": VERDICT_EXCLUDED,
        "gate_allowed": gate["allowed"],
        "gate_class": gate["class"],
        "gate_refusals": list(gate["refusals"]),
        "unmeasured_keys": list(cmb.UNMEASURED_KEYS),
        "persistent_allocation_delta": None,
        "temporary_peak_allocation_delta": None,
        "host_memory_delta": None,
        "cuda_graph_allocation_implications": "not admitted, so not bounded here; the companion ledger reports it UNMEASURED",
        "per_slot_scaling": "not admitted, so not bounded here; the companion ledger reports it UNMEASURED",
        "concurrency_and_context_constraints": "not admitted, so not bounded here",
        "required_baseline_headroom": None,
        "unknown_or_unverified_allocations": {k: {"status": "UNMEASURED", "bytes": None} for k in cmb.UNMEASURED_KEYS},
        "unknown_count": len(cmb.UNMEASURED_KEYS),
        "unbounded_allocation_present": False,
        "default_off_confirmed": True,
        "gate": "BASALT_QWEN4_QSA_SELECTOR (default 0/off) for the engine track; the companion table itself is never allocated",
        "gate_source": "results/starfire/screening-build.md B01 'Behavior when off: Default 0/off; no numerical change'",
        "reasons": [
            "B01 is out of this operation's scope by directive, and the screening configuration MUST NOT carry the "
            "companion: no --indexer-repr i8g8, no companion table allocation, nothing in the screening flags that "
            f"would allocate the {i8.ROW_BYTES} B/row companion object tools/starfire/indexer_i8g8.py describes.",
            "The companion's own admission verdict is UNCHANGED at allowed=false "
            "(results/starfire/companion/admission.json), and this module neither recomputes nor relaxes it.",
            "The six UNMEASURED companion ledger lines do not close "
            f"({', '.join(cmb.UNMEASURED_KEYS)}), so the companion cannot be admitted at any configuration.",
        ],
        "evidence_class": CLASS,
        "claims_a_measurement": False,
        "screening_config_rule": (
            "the screening configuration must NOT carry the companion: no --indexer-repr i8g8, no companion table "
            "allocation, nothing in the screening flags that would allocate the 160 B/row companion object "
            "tools/starfire/indexer_i8g8.py describes."),
        "companion_row": {"bytes": i8.ROW_BYTES, "layers": i8.LAYERS, "idx_block": i8.IDX_BLOCK},
    }


# ------------------------------------------------------------------------------------------- S1


def s1_bounds() -> dict:
    """S1: the narrow GDN verify MAXT bucket. The delta is zero and the derivation is the point.

    `rec_rows(maxt) = maxt <= 8 ? 8 : maxt` (gdn_rec_narrow.rec_rows) is the SHARED-MEMORY row count and is
    UNCHANGED by the candidate: `report()["rec_rows_identical_under_both"]` is True over the whole 1..kDecMaxT
    domain. What changes is which MAXT a window selects, so the only new object is one kernel instantiation at
    MAXT = 3 (`new_instantiations()` == [3]). An instantiation is STATIC CODE: it is compiled into the object, it is
    not a pooled allocation, and it cannot appear in a VRAM or host allocation delta. The kernel's own dynamic smem
    request is a function of the staged rows, which `rec_rows` says are identical under both bucketings, so the
    per-launch request is unchanged too.
    """
    tbl = _S1.shape_table()
    identical = all(r["rec_rows"] == r["rec_rows_narrow"] for r in tbl)
    new_inst = _S1.new_instantiations()
    return {
        "persistent_bytes": 0,
        "persistent_source": (
            "tools/starfire/gdn_rec_narrow.py rec_rows(): the shared-memory row count is identical under both "
            "bucketings (rec_rows_identical_under_both is True over 1..KDEC_MAX_T="
            f"{_S1.KDEC_MAX_T}), so no staged-rows allocation changes."),
        "temporary_peak_bytes": 0,
        "temporary_peak_source": (
            "gdn_rec_narrow.rec_rows(maxt) = 8 if maxt <= 8 else maxt, unchanged by the bucket; the candidate moves "
            "which MAXT a window picks, not how many rows are staged."),
        "host_bytes": 0,
        "host_source": ("gdn_rec_narrow: no host-side object is added by the candidate; the flag is one bool read "
                        "at launch selection, and the model holds no per-slot or per-window state."),
        "new_instantiations": new_inst,
        "rec_rows_identical_under_both": identical,
        "dead_tokens_removed_total": _S1.report()["dead_tokens_removed_total"],
        "instantiation_note": (
            f"new_instantiations() == {new_inst}: MAXT=3 is reached for the first time. That is new STATIC code "
            "(object bytes and register pressure), not a pooled allocation; it is bounded by the compiler, not by "
            "any memory ledger, and it does not scale with slots, context or concurrency."),
        "per_slot_scaling_note": (
            "no per-slot term: the MAXT bucket is chosen per launch from the window's own width, so the bound does "
            "not grow with slots or context length."),
        "concurrency_note": (
            "no concurrency term: the candidate changes a bucket edge inside one kernel launch. kDecMaxT=16 is the "
            "engine's whole domain and the flag adds no object beyond the single MAXT=3 instantiation."),
        "unbounded_allocation": False,
        "unknowns": {},
    }


# ------------------------------------------------------------------------------------------- S2


def s2_bounds() -> dict:
    """S2: the QSA verify staging depth. The bound is `max(vsmem_bytes)` over the staged depths, taken from the model.

    The candidate makes the wide (two-row) verify arm stage VSTG_ONE = 4 tiles instead of VSTG_WIDE = 1, so the
    dynamic shared-memory request grows by `per_stage_bytes()` per added stage. The upper bound is therefore the
    largest struct size the model can produce at the accepted staging depths, computed by
    [`qsa_verify_stage.vsmem_bytes`](qsa_verify_stage.py) and not re-derived here.

    The second fact the bound has to carry is the 48 KiB opt-in floor: `opt_in_merge` returns early at or below
    `OPT_IN_FLOOR`, so a stage count whose struct is at or below 49,152 B never asks for the dynamic-smem opt-in, and
    one above it does. STG2 and STG3 cross that floor. That is an OCCUPANCY and launch-shape effect, not a VRAM
    allocation: the request is granted or not by the device, and whether it is granted is a device property that is
    NOT recorded in this repository and is NOT asserted here.
    """
    # The depths the candidate can actually ask for: the one-row arm at 4, and the wide arm at 1 (pristine) or 4
    # (flag on). The bound is the largest struct size the model produces at those depths.
    depths = (_S2.VSTG_ONE, _S2.VSTG_WIDE)
    per_depth = {d: _S2.vsmem_bytes(d) for d in depths}
    bound = max(per_depth.values())
    crossing = {d: _S2.opt_in_requested(_S2.vsmem_bytes(d)) for d in depths}
    wide = _S2.launch_shape(2, True)
    return {
        "persistent_bytes": 0,
        "persistent_source": (
            "S2 changes a staging DEPTH inside a kernel launch. VSmem is dynamic shared memory requested per launch "
            f"(qsa_verify_stage.vsmem_bytes: {per_depth}), which is freed at kernel end; nothing is pooled, so the "
            "persistent delta is 0 B. The flag itself is one bool (`--exp qsa_verify_deep_stage`, default 0)."),
        "temporary_peak_bytes": bound,
        "temporary_peak_source": (
            "qsa_verify_stage.vsmem_bytes at the widest staged depth the model produces: "
            f"{ {f'STG{d}': v for d, v in per_depth.items()} } -> bound {bound} B "
            f"({bound / 1024:.1f} KiB). per_stage_bytes() = {_S2.per_stage_bytes()} B and shared_tail_bytes() = "
            f"{_S2.shared_tail_bytes()} B are the split the bound is made of."),
        "host_bytes": 0,
        "host_source": ("qsa_verify_stage: no host-side object is added; the arm choice is a branch inside "
                        "verify_attn_launch, and the module holds no state between calls."),
        "cuda_graph_note": (
            "A kernel's dynamic-smem request is part of the launch, so a graph that captures the verify launch "
            "captures the request with it. The recorded graph figure is the incumbent's "
            f"({GRAPH_HEADROOM_MIB:.0f} MiB at 48 row counts, {GRAPH_HEADROOM_SOURCE}); the increment a larger smem "
            "request makes to an already-captured graph is NOT recorded and is listed as unknown."),
        "per_slot_scaling_note": (
            "no per-slot term: VSmem is per BLOCK (one launch), not per slot. The bound does not grow with slots, "
            "context length or concurrency."),
        "concurrency_note": (
            "the request is per-launch, so concurrent slots each request the same per-block amount from their own "
            "SM budget; nothing is shared or pooled across slots, and no concurrency multiplier enters the bound."),
        "opt_in_crossing": crossing,
        "opt_in_floor_bytes": S2_OPT_IN_FLOOR_BYTES,
        "opt_in_note": (
            f"opt_in_merge returns early at or below {S2_OPT_IN_FLOOR_BYTES} B "
            f"(qsa_verify_stage.py OPT_IN_FLOOR, qsa_dec_attn_body.inc:1136). The depths that cross it are "
            f"{sorted(d for d, asks in crossing.items() if asks)}. Crossing is a launch-shape / occupancy effect, "
            "not a pool allocation, and whether cudaFuncSetAttribute then GRANTS the request is a device property."),
        "wide_arm_with_flag": {"arm": wide["arm"], "stg": wide["stg"], "vsmem_bytes": wide["vsmem_bytes"],
                               "opt_in_requested": wide["opt_in_requested"]},
        "unbounded_allocation": False,
        "unknowns": {
            "grant_of_the_larger_dynamic_smem_request": {
                "bytes": None,
                "why_unknown": (
                    "whether cudaFuncSetAttribute grants a request above the 48 KiB floor is a device property; no "
                    "figure for it exists in this repository and none is invented here."),
                "bounded_step": (
                    "a bounded kernel-harness launch at the widest staging depth answers it: either the launch "
                    f"returns (granted) or cudaFuncSetAttribute reports failure (not granted). Recorded bounded "
                    f"step: {S2_GRANT_CHECK_CITATION}; the {bound} B request here is derived from qsa_verify_stage, "
                    "not taken from the plan."),
            },
            "occupancy_left_by_the_larger_request": {
                "bytes": None,
                "why_unknown": (
                    "occupancy is blocks-per-SM against the device's shared-memory budget, and that budget is not "
                    "recorded in this repository. The bound above is the REQUEST, which is exact; the resulting "
                    "occupancy is not computable from recorded constants."),
                "bounded_step": "the same bounded launch reports the achieved occupancy and the grid it took.",
            },
            "graph_capture_increment_for_the_larger_request": {
                "bytes": None,
                "why_unknown": (
                    f"the recorded graph figure is {GRAPH_HEADROOM_BYTES} B for the INCUMBENT's captured batch "
                    "window graphs. The increment a larger dynamic-smem request makes to an already-captured graph "
                    "is not recorded anywhere in this repository."),
                "bounded_step": (
                    "the bounded screening run captures its graphs and reports the graph pool it holds; that is a "
                    "log read inside the window the run already pays."),
            },
        },
    }


# ------------------------------------------------------------------------------------------- S3


def s3_bounds() -> dict:
    """S3: the NVFP4 low-M gate/up host bound. Narrowing a predicate cannot allocate.

    The candidate replaces a host bound: the pristine rule admits a call whose TOTAL entry count is `<= 16`
    (gu_lowm40.GU_ROWS2_BOUND, iq_kernels.cu:3803's GU_CASE) and the candidate's admits `<= 1`
    (gu_lowm40.GU_LOWM40_BOUND). The candidate's arm is a strict SUBSET of the pristine arm's, so it can only ever
    fire on a call the pristine rule already took. Fewer calls take the rows-2 shape means fewer blocks are
    launched, and `blocks()` says how many: (n_ff + GU_ROWS - 1) / GU_ROWS against 2 * n_ff. A smaller grid is not a
    memory delta of any kind -- no buffer, no scratch, no pool row.
    """
    n_ff = 512      # gu_lowm40.report()'s own n_ff_modelled, kMoe.ff / kA3b.ff
    return {
        "persistent_bytes": 0,
        "persistent_source": (
            "gu_lowm40.lowm40_eligible(on, cap_entries, bound=GU_LOWM40_BOUND) is a pure host predicate over the "
            "call's entry count. It allocates nothing and holds nothing between calls."),
        "temporary_peak_bytes": 0,
        "temporary_peak_source": (
            "the kernel the bound admits (native_gu_rows2_kernel) is the kernel the pristine bound already admitted "
            f"for cap_entries <= {_S3.GU_ROWS2_BOUND}; the candidate admits a strict SUBSET of it, so no new buffer "
            "is reached. gu_lowm40.report()['what_the_candidate_actually_adds']['honesty'] records that the "
            "candidate changes which bound decides, not which calls are served."),
        "host_bytes": 0,
        "host_source": f"one comparison against a constant; gu_lowm40.GU_LOWM40_BOUND = {_S3.GU_LOWM40_BOUND}.",
        "grid_note": (
            f"gu_lowm40.blocks(cap=1, n_ff={n_ff}, rows2=True) = {_S3.blocks(1, n_ff, True)} against "
            f"{_S3.blocks(1, n_ff, False)} blocks for the multi shape; the candidate can only reduce the grid."),
        "per_slot_scaling_note": (
            "no per-slot term: the bound is evaluated per CALL against that call's own entry count "
            "(cap_entries), so it does not grow with slots, context length or concurrency."),
        "concurrency_note": (
            "no concurrency term: each call evaluates the predicate on its own entry count. gu_lowm40.GU_ROWS = 8 "
            "rows a block sets the grid, not a memory footprint."),
        "unbounded_allocation": False,
        "unknowns": {},
    }


# ------------------------------------------------------------------------------------------- S4


def s4_bounds() -> dict:
    """S4: the pair tile kernel's weight-ring depth. A larger dynamic-smem request, bounded by the kernel's own cap.

    The ring depth is a template parameter and `smem_bytes` is the request the kernel makes: `128 +
    RED_BYTES_PER_BUF + GRID_BYTES + ring * slot_bytes`. Going from depth 2 to depth 3 adds one slot. The bound is
    `smem_bytes` at the DEEP depth over the widest pair shape the engine is compiled for, evaluated by
    [`pair_ring.smem_bytes`](pair_ring.py) with [`pair_ring.sb_bytes`](pair_ring.py) for the format widths -- not
    re-derived here. `pair_ring.SMEM_CAP` (99 KiB, dense_tc.cu:1630) is the engine's own ceiling and the deep-depth
    request must sit under it or `dense_tc_pair_supported` refuses the shape and the kernel is not taken at all.

    The structural fact this bound has to be honest about: S4 has never been ENGINE-BUILT. It is compiled as a
    standalone object in the screening build and it is in the screening binary only, not in the S-track binary. Its
    footprint has therefore never existed inside an engine. That is not a reason to BLOCK it -- the first bounded
    step (build it into an engine and run the kernel harness) resolves it -- so the verdict is
    REQUIRES_MEASUREMENT with the build named as the gap-closing step.
    """
    widths = {name: _S4.shape_widths(name) for name in _S4.SHAPES}
    # The two formats the pair kernel actually runs at, per pair_ring.report(): Q4_K (12) and the int8-row form.
    # Every case's slot size is computed with pair_ring.slot_bytes (pair_ring.py:246-259) and its request with
    # pair_ring.smem_bytes (pair_ring.py:262-273); neither is re-derived here.
    cases = []
    for name, w in widths.items():
        for t in (12, _S4.K_NATIVE_I8_ROW):
            n_in = w["n_embd"]
            slot = _S4.slot_bytes(t, t, n_in)
            at2 = _S4.smem_bytes(t, t, n_in, _S4.RING_DEFAULT)
            at3 = _S4.smem_bytes(t, t, n_in, _S4.RING_DEEP)
            cases.append({"shape": name, "type": t, "n_in": n_in, "slot_bytes": slot,
                          "smem_ring2": at2, "smem_ring3": at3,
                          "over_cap_at_deep": at3 > _S4.SMEM_CAP,
                          "supported_at_deep": _S4.pair_supported(t, t, n_in, _S4.RING_DEEP)})
    # The SOURCE-DERIVED maximum over the six modelled shape/format cases: the largest dynamic-smem request the
    # six-case model computes at RING_DEEP, cap or no cap. Arithmetic on pair_ring's own constants only.
    source_derived_bound = max(c["smem_ring3"] for c in cases)
    cap_over = max(0, source_derived_bound - _S4.SMEM_CAP)
    # The largest request the engine's OWN gate will actually take at the deep depth. A shape over SMEM_CAP is
    # refused by pair_supported and falls back to dense_proj's separate projections, so it never launches and never
    # asks the device for those bytes. The two figures are DIFFERENT things and are reported separately:
    #   * source_derived_bound -- what the six-case model computes;
    #   * gate_accepted_bound -- the largest of those the engine's own gate takes at RING_DEEP.
    # Only the gate-accepted figure is a request a launch could make. The source-derived figure is a model output.
    gate_accepted_bound = max(c["smem_ring3"] for c in cases if c["supported_at_deep"])
    # `bound` is the figure this record publishes as the candidate's device-side bound: the gate-accepted one.
    bound = gate_accepted_bound
    # The widest slot the six-case model produces, and the case that produces it.
    widest_modelled_slot = max(c["slot_bytes"] for c in cases)
    widest_slot_case = next(c for c in cases if c["slot_bytes"] == widest_modelled_slot)
    # The 61,568 B figure the qualification ladder records alongside 75,392 B is a kMoe/kA3b Q4_K ring-3 request
    # (pair_ring.py:257-259 at n_in 2048, type 12), NOT a kFlash figure. It matches two of the six cases and is
    # recorded as such rather than relabelled.
    ladder_narrow = _S4.smem_bytes(12, 12, 2048, _S4.RING_DEEP)
    ladder_narrow_matches = sorted(f"{c['shape']}/t{c['type']}" for c in cases if c["smem_ring3"] == ladder_narrow)
    # The `6,272 + 3 * 38,400` shape the escalation asked to be checked. It is NOT a figure this model produces:
    # no slot_bytes value in the six-case model is 38,400 B, and the sum is not any case's request. Recorded as a
    # checked-and-rejected figure rather than adopted, because adopting it would state a bound with no source.
    escalation_slot = 38400
    escalation_sum = _S4.SMEM_BASE_BYTES + _S4.RING_DEEP * escalation_slot
    escalation_slot_is_modelled = any(c["slot_bytes"] == escalation_slot for c in cases)
    escalation_sum_is_modelled = any(c["smem_ring3"] == escalation_sum for c in cases)
    # Every super-block width pair_ring records, so the absence of a 240 B width is evidence and not an assumption.
    recorded_slot_widths = sorted({width for width in
                                   (_S4.sb_bytes(t) for t in _S4.PAIR_TYPES)} |
                                  {width for width in
                                   (_S4.sb_bytes_lq(t) for t in _S4.PAIR_TYPES)})
    slot_width_needed_for_38400 = escalation_slot // (16 * (2560 // 256))
    return {
        "persistent_bytes": 0,
        "persistent_source": (
            "S4 moves SCHEDULING DEPTH only (pair_ring.copies_outstanding_at_depth: ring - 1 outstanding copies). "
            "The extra slot is dynamic shared memory inside the launch (pair_ring.smem_bytes = 128 + "
            "RED_BYTES_PER_BUF + GRID_BYTES + ring * slot_bytes), freed at kernel end; nothing is pooled, so the "
            "persistent delta is 0 B."),
        "temporary_peak_bytes": bound,
        "temporary_peak_source": (
            "The published device bound is the GATE-ACCEPTED maximum: max over the compiled shapes "
            "pair_ring.pair_supported() accepts at RING_DEEP of pair_ring.smem_bytes(t, t, n_in, RING_DEEP, db=False)"
            f" = {gate_accepted_bound} B ({gate_accepted_bound / 1024:.1f} KiB), from "
            f"{ {c['shape'] + '/t' + str(c['type']): c['smem_ring3'] for c in cases if c['supported_at_deep']} }. "
            "Citations, all in tools/starfire/pair_ring.py: the base is pair_ring.py:272 "
            f"`base = 128 + RED_BYTES_PER_BUF + GRID_BYTES` = 128 + {_S4.RED_BYTES_PER_BUF} (pair_ring.py:49) + "
            f"{_S4.GRID_BYTES} (pair_ring.py:52) = {_S4.SMEM_BASE_BYTES} B; the slot is pair_ring.py:246-259 "
            "`slot_bytes = max(tb0, tb1)`, `tbN = 16 * (n_in // 256) * pair_sb(lq, tN)`; the request is "
            "pair_ring.py:273 `base + ring * slot_bytes`; the cap is pair_ring.py:69 / dense_tc.cu:1630 "
            f"`SMEM_CAP = 99 * 1024` = {_S4.SMEM_CAP} B. Arithmetic for the gate-accepted case: "
            f"{_S4.SMEM_BASE_BYTES} + {_S4.RING_DEEP} * 23040 = {gate_accepted_bound} B. These models are db=False; "
            "the optional DB plane (pair_ring.py:273) is not added here and no figure is a runtime measurement."),
        "source_derived_maximum_bytes": source_derived_bound,
        "source_derived_maximum_source": (
            "SEPARATE FROM THE GATE-ACCEPTED BOUND ABOVE. The largest request the six-case model computes at "
            "RING_DEEP, cap or no cap: max over all six cases of pair_ring.smem_bytes(t, t, n_in, RING_DEEP, "
            f"db=False) = {source_derived_bound} B, at {widest_slot_case['shape']}/t{widest_slot_case['type']}. "
            f"It exceeds pair_ring.SMEM_CAP = {_S4.SMEM_CAP} B by {cap_over} B, so pair_ring.pair_supported "
            "(pair_ring.py:281-291) REFUSES it and it is not a reachable request. It is reported as what the model "
            "computes, never as what may be asked of a device. Citations: pair_ring.py:262-273 (base and request), "
            "pair_ring.py:246-259 (slot), pair_ring.py:69 (cap). NOT A MEASUREMENT."),
        "gate_accepted_maximum_bytes": gate_accepted_bound,
        "gate_accepted_vs_source_derived_note": (
            f"{gate_accepted_bound} B is the GATE-ACCEPTED maximum (the largest modelled request "
            "pair_ring.pair_supported takes at RING_DEEP, pair_ring.py:281-291). "
            f"{source_derived_bound} B is the SOURCE-DERIVED maximum (the largest the six-case model computes). "
            "The two are different quantities and are never conflated: the source-derived figure is refused by the "
            "engine's own cap and never reaches a launch. The over-cap excess is "
            f"{source_derived_bound} - {_S4.SMEM_CAP} = {cap_over} B."),
        "non_matching_ladder_figure": {
            "bytes": ladder_narrow,
            "citations": "docs/starfire/GPU_QUALIFICATION_LADDER.md:427; pair_ring.py:257-259 at n_in 2048, type 12",
            "matches": ladder_narrow_matches,
            "statement": (
                f"The qualification ladder's narrower S4 figure of {ladder_narrow:,} B is NOT a kFlash request. It "
                f"is pair_ring.smem_bytes(12, 12, 2048, RING_DEEP) = {_S4.SMEM_BASE_BYTES} + 3 * 18432 = "
                f"{ladder_narrow} B, and it matches the two modelled cases {ladder_narrow_matches} at n_in 2048. "
                "It matches NONE of the kFlash cases. It is a real modelled case, not an invented figure, and it is "
                "recorded as a correspondence rather than relabelled as a kFlash bound."),
        },
        "escalation_figure_checked_and_rejected": {
            "figure_bytes": escalation_sum,
            "slot_bytes_assumed": escalation_slot,
            "status": "REJECTED -- no source in this repository produces it",
            "citations": ("pair_ring.py:246-259 (slot_bytes = max(tb0, tb1), tbN = 16 * (n_in // 256) * pair_sb), "
                          "pair_ring.py:58-59 (SB_BYTES / SB_BYTES_LQ_EXTRA), "
                          "pair_ring.py:272-273 (base + ring * slot_bytes)"),
            "why_rejected": (
                f"The escalation asked for a source-derived maximum of {escalation_sum:,} B as "
                f"`{_S4.SMEM_BASE_BYTES:,} + 3 * {escalation_slot:,}`. That slot figure does not exist in the "
                f"source: pair_ring.slot_bytes is 16 * (n_in // 256) * pair_sb, and at kFlash's n_in 2560 that is "
                f"16 * 10 * pair_sb, so a {escalation_slot:,} B slot needs pair_sb = {slot_width_needed_for_38400} B. "
                f"No width pair_ring records is {slot_width_needed_for_38400} B: the recorded widths are "
                f"{recorded_slot_widths} (pair_ring.py:58-59), and the widest is 272 B (type 8). The widest slot the "
                f"six-case model actually produces is {widest_modelled_slot:,} B at "
                f"{widest_slot_case['shape']}/t{widest_slot_case['type']}, whose ring-3 request is "
                f"{widest_slot_case['smem_ring3']:,} B. No modelled case equals {escalation_sum:,} B "
                f"(escalation_sum_is_modelled={escalation_sum_is_modelled}), and no modelled slot equals "
                f"{escalation_slot:,} B (escalation_slot_is_modelled={escalation_slot_is_modelled}). Adopting the "
                "figure would publish a bound with no source behind it, so it is recorded here as checked and "
                "rejected instead. The source-derived maximum that IS supported is "
                f"{source_derived_bound:,} B, cited above."),
            "escalation_slot_is_modelled": escalation_slot_is_modelled,
            "escalation_sum_is_modelled": escalation_sum_is_modelled,
            "widest_modelled_slot_bytes": widest_modelled_slot,
            "widest_modelled_slot_case": f"{widest_slot_case['shape']}/t{widest_slot_case['type']}",
            "widest_modelled_slot_case_ring3_bytes": widest_slot_case["smem_ring3"],
            "recorded_slot_widths_bytes": recorded_slot_widths,
            "slot_width_needed_for_the_escalation_figure_bytes": slot_width_needed_for_38400,
        },
        "host_bytes": 0,
        "host_source": "the flag is one integer read at gate time (pair_ring.gate_value); no host object is added.",
        "cases": cases,
        "cap_headroom_bytes": _S4.SMEM_CAP - gate_accepted_bound,
        "over_cap_at_deep_bytes": cap_over,
        "bound_of_shapes_the_gate_takes": gate_accepted_bound,
        "bound_of_shapes_the_gate_takes_source": (
            f"max over the compiled shapes pair_ring.pair_supported() accepts at RING_DEEP: {gate_accepted_bound} B, "
            f"against pair_ring.SMEM_CAP = {_S4.SMEM_CAP} B (pair_ring.py:69, dense_tc.cu:1630). The {cap_over} B by "
            "which the widest modelled request exceeds that cap is not part of the reachable request. "
            "pair_supported refuses the over-cap case, so its engine gate does not take the pair path; the recorded "
            "fallback is dense_proj's separate projections (pair_ring.shapes_narrowed reports narrowed=True). This "
            "is a modelled gate decision, NOT evidence of a runtime launch or device grant. Recorded bounded-step "
            f"corroboration: {S4_GRANT_CHECK_CITATION}; these figures are derived from pair_ring, not imported from "
            "the plan."),
        "grant_check_request_bytes": {
            "kFlash_q4k": next(c["smem_ring3"] for c in cases
                               if c["shape"] == "kFlash" and c["type"] == 12),
            "kFlash_int8_row": next(c["smem_ring3"] for c in cases
                                    if c["shape"] == "kFlash" and c["type"] == _S4.K_NATIVE_I8_ROW),
            "kMoe_q4k": next(c["smem_ring3"] for c in cases
                             if c["shape"] == "kMoe" and c["type"] == 12),
            "kMoe_int8_row": next(c["smem_ring3"] for c in cases
                                  if c["shape"] == "kMoe" and c["type"] == _S4.K_NATIVE_I8_ROW),
            "kA3b_q4k": next(c["smem_ring3"] for c in cases
                             if c["shape"] == "kA3b" and c["type"] == 12),
            "kA3b_int8_row": next(c["smem_ring3"] for c in cases
                                  if c["shape"] == "kA3b" and c["type"] == _S4.K_NATIVE_I8_ROW),
        },
        "grant_check_request_bytes_source": (
            "The six values are direct lookups into the six-case arithmetic produced from pair_ring.slot_bytes "
            "(pair_ring.py:246-259) and pair_ring.smem_bytes (pair_ring.py:262-273); no value is independently "
            "typed or imported from the qualification plan."),
        "grant_check_request_bytes_provenance_note": (
            "The six modelled requests include the two planned-check sizes 75,392 B and 61,568 B, plus four "
            "smaller model outputs. This is source arithmetic provenance only; it does not claim that the "
            "qualification plan originally enumerated all six keys."),
        "grant_check_figure_note": (
            "The kFlash Q4_K and int8-row requests are the two grant-check figures recorded in the S4 qualification "
            "obligation. kMoe and kA3b have smaller modelled requests. This is a correspondence between recorded "
            "request arithmetic and a planned check, not a claim that the 75,392 B bound includes every smaller "
            "shape or that any check has executed."),
        "narrowed_shapes": (
            "pair_ring.shapes_narrowed() reports which shapes are supported at depth 2 but NOT at depth 3: those "
            "fall back to dense_proj's separate projections. They do not fail and they do not run a kernel whose "
            "request was never granted, so the narrowing is a throughput effect, not a memory effect."),
        "instantiation_note": (
            "the patch carries TWELVE instantiations where the engine had six (six (XR, DB, LQ) shapes at depth 2 "
            "and the same six at depth 3). That is static object code, not a pooled allocation."),
        "per_slot_scaling_note": (
            "no per-slot term: the ring is per BLOCK. slot_bytes is a function of the tile's n_in and the format's "
            "super-block width (pair_ring.sb_bytes), both compile-time constants, so the bound does not grow with "
            "slots or context."),
        "concurrency_note": (
            "the request is per-launch, so concurrent blocks each take the same per-block amount from their own SM "
            "budget; no concurrency multiplier enters the bound. n_in is the compiled shape's width, not a runtime "
            "context length."),
        "unbounded_allocation": False,
        "unknowns": {
            "engine_resident_footprint_of_the_deep_ring": {
                "bytes": None,
                "why_unknown": (
                    "S4 has never been ENGINE-BUILT: it is a standalone nvcc object in the screening build and it "
                    "is in the screening binary only, not in the S-track binary. Its footprint has never existed "
                    "inside an engine, so no engine-resident figure for it exists anywhere in this repository."),
                "bounded_step": (
                    "build S4 into an engine and run the bounded kernel harness at depth 3; the load log and the "
                    "harness report the residency and the achieved occupancy. This is the first bounded step and it "
                    "is what keeps the verdict at REQUIRES_MEASUREMENT rather than BLOCKED."),
            },
            "grant_of_the_larger_request": {
                "bytes": None,
                "why_unknown": (
                    "whether cudaFuncSetAttribute grants the deep-depth request on the target device is a device "
                    "property; the engine's own cap (pair_ring.SMEM_CAP) says the request is ACCEPTED BY THE GATE, "
                    "not that the device grants it."),
                "bounded_step": (
                    "the same bounded harness answers the grant. Recorded bounded step: "
                    f"{S4_GRANT_CHECK_CITATION}. Executing no check here."),
            },
            "graph_capture_increment_for_the_larger_request": {
                "bytes": None,
                "why_unknown": (
                    f"the recorded graph figure is {GRAPH_HEADROOM_BYTES} B for the INCUMBENT's captured batch "
                    "window graphs. Twelve instantiations at two ring depths change what a capture can hold, and "
                    "the increment is not recorded."),
                "bounded_step": "the bounded screening run reports the graph pool it holds after capture.",
            },
        },
    }


# ------------------------------------------------------------------------------------------- B07


def b07_bounds() -> dict:
    """B07: the prompt-read span accounting. Zero persistent memory, and the bound is on the REPORTING overhead.

    The spans [`scratch_accounting.SPANS`](scratch_accounting.py) lists are INCUMBENT memory: the prompt-read region,
    the verifier arena, the captured batch-window graphs and the reserve-plus-headroom floor all exist today. B07 adds
    span reporting and the `layout_fits` check over spans the engine already computes. It reuses nothing, resizes
    nothing and enables nothing (its own module docstring says so, and its gate is default-off). So the persistent
    delta is 0 B and the only thing that can be bounded is the reporting overhead itself.

    The reporting overhead is bounded by the number of span NAMES it can report, because a span report is a table of
    names and byte counts: [`scratch_accounting.HC_READ_WRITES`](scratch_accounting.py) has two names and
    `HC_READ_READS` has five, so a full report is at most seven entries of (name, offset, length). A per-entry
    figure of 128 B is far above any C struct holding (char[32], off_t, off_t, char[16]) and is stated as an upper
    bound, not a measurement.
    """
    spans = {s[0]: int(s[1]) for s in _B07.SPANS}
    report_entries = len(_B07.HC_READ_WRITES) + len(_B07.HC_READ_READS)
    per_entry_bytes = 128          # a generous upper bound on (name, offset, length, role); see the docstring
    host_bound = report_entries * per_entry_bytes
    return {
        "persistent_bytes": 0,
        "persistent_source": (
            "B07 is ACCOUNTING ONLY. The spans it reports "
            f"({sorted(spans)}) are incumbent memory, not new: prompt_read_region {spans['prompt_read_region']} B, "
            f"verifier_arena {spans['verifier_arena']} B, batch_window_graphs {spans['batch_window_graphs']} B, "
            f"reserve_plus_headroom {spans['reserve_plus_headroom']} B, all from scratch_accounting.SPANS. The "
            "candidate adds reporting and a layout_fits check over spans the engine already computes; it reuses "
            "nothing and resizes nothing."),
        "temporary_peak_bytes": 0,
        "temporary_peak_source": (
            "layout_fits() is a pure predicate over (offset, length) pairs the reader already has "
            "(scratch_accounting.layout_fits); it allocates no buffer and writes no span."),
        "host_bytes": host_bound,
        "host_source": (
            "scratch_accounting.HC_READ_WRITES / HC_READ_READS: "
            f"the reporting overhead, bounded as {report_entries} span entries "
            f"({len(_B07.HC_READ_WRITES)} writers {list(_B07.HC_READ_WRITES)} + {len(_B07.HC_READ_READS)} readers "
            f"{list(_B07.HC_READ_READS)}) at {per_entry_bytes} B each. No span report entry can exceed the largest "
            f"recorded span it names ({max(spans.values())} B), because an entry holds a name and two offsets, not "
            "the span."),
        "spans_reported": spans,
        "per_slot_scaling_note": (
            "no per-slot term: the span table is per PROCESS, keyed by span name. The reported byte counts scale "
            "with prompt length (the recorded prompt_read_region is 3.30 GiB at a 16,385-token warm prompt, "
            "0.37 GiB at 157 tokens), but that is INCUMBENT memory the candidate reports, not memory it adds."),
        "concurrency_note": (
            "no concurrency term in the candidate's own delta: the reporting table has one entry per span name "
            "regardless of how many slots are running. The spans it REPORTS do scale with the run, and those are "
            "already charged to the incumbent."),
        "unbounded_allocation": False,
        "unknowns": {
            "runtime_span_peaks": {
                "bytes": None,
                "why_unknown": (
                    "the spans above are RECORDED sizes from docs/aftershock/AS04_MEMORY.md and "
                    "docs/phoenix/UPSTREAM_CORRECTNESS_AUDIT.md, at recorded prompt lengths. A live run's actual "
                    "span peaks at this repository's prompt lengths are not recorded, and the module's own "
                    "measured_scope_placeholder says so."),
                "bounded_step": (
                    "BASALT_QWEN4_HC_SCRATCH_AUDIT=1 on the bounded screening run prints the span peaks; that is a "
                    "log read inside a window the run already pays, not a new allocation."),
            },
        },
    }


# ------------------------------------------------------------------------------------------- B10


def b10_bounds() -> dict:
    """B10: the duplicate BF16 hyper-connection rows. The report arm is zero; the drop arm is bounded by a formula.

    Two arms, both default-off, and the bound has to be per arm rather than one number.

    REPORT ARM (`--exp hc_dup_report`, default 0): a log read over a registry the engine already holds. Zero delta.
    `hc_rows.duplicate_bytes()` is pure arithmetic over recorded section sizes and allocates nothing.

    DROP ARM (`--exp hc_dup_drop`, default 0): compacts the duplicate inject rows out of the arena. Its upper bound
    is `hc_rows.HC_BF16_ROW_BYTES * (number of injected rows)`, and the row count is NOT recorded as a constant, so
    the count is stated as a FORMULA over the recorded section geometry rather than as a figure: the loosest
    defensible inject-row count from those recorded constants is one injected row per recorded `hc_rows.HC8_ENTRIES`
    entry, times `hc_rows.HC_BF16_ROW_BYTES` B a row. That is an upper bound on the injection, NOT a measured
    injection count, and it is labelled so.
    """
    dup = _B10.duplicate_bytes()
    inject_row_bound = _B10.HC8_ENTRIES          # one injected row per recorded hc8 entry: the loosest bound
    drop_bound_bytes = _B10.HC_BF16_ROW_BYTES * inject_row_bound
    return {
        "persistent_bytes": 0,
        "persistent_source": (
            "the REPORT arm (`--exp hc_dup_report`, default 0) reads a registry the engine already holds and prints "
            f"counts; hc_rows.duplicate_bytes() is pure arithmetic over {dup['dense_pool_bytes']} B dense + "
            f"{dup['hc8_bytes']} B hc8. No BF16 pointer is discarded by the report. The DROP arm "
            "(`--exp hc_dup_drop`, default 0) REMOVES bytes, so its persistent delta is <= 0."),
        "temporary_peak_bytes": 0,
        "temporary_peak_source": (
            "neither arm allocates a scratch buffer: the report counts, and the drop skips inject rows the plan "
            "would have written (results/starfire/all-off-config-comparison.md: `dropped` is always false with the "
            "flag unset and the layer_plan inject-skip branches are unreachable)."),
        "host_bytes": 0,
        "host_source": (
            "the report writes log lines; the drop writes nothing. hc_rows.bf16_rows_equal() compares two views of "
            "tensors the loader already has, it does not copy them."),
        "drop_arm_bound_bytes": drop_bound_bytes,
        "drop_arm_bound_formula": (
            f"hc_rows.HC_BF16_ROW_BYTES ({_B10.HC_BF16_ROW_BYTES} B) x inject-row bound ({_B10.HC8_ENTRIES} = "
            "hc_rows.HC8_ENTRIES, one injected row per recorded hc8 entry). The ROW COUNT itself is not a recorded "
            "constant, so this is an upper bound on the injection and not a measured injection count; a tighter "
            "per-token figure would be HC_DIM x HC_COUNT x layers, which is smaller."),
        "recorded_duplication": {
            "dense_pool_bytes": dup["dense_pool_bytes"],
            "dense_pool_mib": dup["dense_pool_mib"],
            "hc8_bytes": dup["hc8_bytes"],
            "hc8_mib": dup["hc8_mib"],
            "hc8_entries": dup["hc8_entries"],
        },
        "per_slot_scaling_note": (
            f"no per-slot term in the CANDIDATE's delta: the duplicate is a pack-level duplication "
            f"({_B10.HC8_ENTRIES} hc8 entries, hc_rows.HC8_ENTRIES), not a per-session object. The inject-row bound "
            f"is {_B10.HC8_ENTRIES} rows x {_B10.HC_BF16_ROW_BYTES} B and does not scale with slots."),
        "concurrency_note": (
            "no concurrency term: the duplication is in the loaded pack, which is shared by every slot. The drop "
            "arm's bound is a constant, so more concurrent slots do not raise it."),
        "unbounded_allocation": False,
        "unknowns": {
            "whether_both_copies_are_resident_in_vram": {
                "bytes": None,
                "why_unknown": (
                    f"the recorded duplication is {dup['dense_pool_mib']} MiB dense holding byte-identical copies of "
                    "the 649 BF16/F32/F16 tensors that are also in `gguf`, plus "
                    f"{dup['hc8_mib']} MiB of derived INT8. Whether the engine keeps BOTH resident in VRAM is "
                    "recorded as [U] in docs/NATIVE_ARTIFACT_INSPECTION.md and is answered by the first load, not "
                    "by arithmetic."),
                "bounded_step": (
                    "hc_dup_report=1 on the bounded screening run answers it from the load-time log lines; the "
                    "qualification ladder already budgets exactly that log read. This is the investigation's own "
                    "subject, so it is a bounded measurement and not a blocker."),
            },
            "inject_row_count": {
                "bytes": None,
                "why_unknown": (
                    "the drop arm's bound is stated as a formula because the injected-row COUNT is not a recorded "
                    "constant; only the row SIZE (hc_rows.HC_BF16_ROW_BYTES) and the entry count "
                    "(hc_rows.HC8_ENTRIES) are."),
                "bounded_step": "the bounded load log prints the inject count, which closes the formula to a figure.",
            },
        },
    }


# ------------------------------------------------------------------------------------------- AD1


def ad1_bounds() -> dict:
    """AD1: adaptive drafting. Fixed-size host tables, bounded by construction, TWO integration blockers.

    VERDICT: REQUIRES_MEASUREMENT. That verdict is carried by two NAMED INTEGRATION BLOCKERS, not by an absent
    production measurement: (1) the Python reference runtime usage and growth remain unverified. (2) the target
    ABI's `sizeof(AdaptiveDraft)` has never been inspected, so the per-slot ceiling is the patch's own stated
    `< 4096` and the resulting 262,145 B table bound is an UNVERIFIED UPPER BOUND, not a measurement. Neither
    blocker is closable by a screening run, and no figure is invented for either. A third, ordinary gap -- the
    speculative-verify scratch -- is the one bounded screening does resolve.

    The C++ controller in `patches/starfire/adaptive-drafting/0001-*.patch` adds
    `include/basalt/core/adaptive_draft.hpp` holding `AdaptiveDraft` and `AdaptiveDraftTable`. Its memory is FIXED
    ARRAYS, and the patch says so in its own words: "Fixed size, no allocation, ~700 bytes a slot", "sizeof(
    AdaptiveDraft) < 4096", "no heap allocation". The bound below is therefore computed ANALYTICALLY from the patch's
    own declared array sizes rather than taken from that comment, and the comment is then used as the cross-check:

      surv_num_[kAdaptiveDraftMaxDepth], surv_den_[kAdaptiveDraftMaxDepth]   2 x 16 x 8 B = 256 B   (double)
      ms_sum_, ms_n_, rows_sum_, rows_n_  each [kCells]                      4 x 32 x 8 B = 1024 B  (double)
      warm_[kCells]                                                          32 x 4 B    = 128 B    (int)
      the scalars, counted from the patch's own member list                  75 B
      AdaptiveDraftTable: slots_[kAdaptiveDraftMaxSlots] plus one bool.

    kAdaptiveDraftMaxSlots = 64, kAdaptiveDraftMaxDepth = 16, kCells = 8 * kProfileCells = 8 * 4 = 32. Both the
    table bound and the per-slot bound are finite, and neither grows with context, with slots-in-flight beyond 64,
    or with concurrency: `AdaptiveDraftTable::in(slot)` refuses any index >= kAdaptiveDraftMaxSlots, so a batch
    larger than 64 is simply not governed and allocates nothing extra.

    The per-slot figure is taken as the PATCH'S OWN STATED CEILING (4096 B), not the analytic field sum. The
    analytic sum of the declared fields is 1483 B, which is BELOW the patch's stated `sizeof(AdaptiveDraft) < 4096`;
    a real C++ struct also carries alignment padding the field sum does not model, so the stated ceiling is the
    conservative upper bound and the field sum is reported alongside it as the composition and as the cross-check
    that the two agree in order of magnitude. The assert enforces that the computed field sum stays inside the
    stated ceiling, so the two cannot drift apart unnoticed.

    The DEVICE gap is named, not hidden: AD1's draft tokens imply speculative verify work, and the scratch that work
    needs is the same unmeasured `scratch_buffers` line the companion ledger reports as UNMEASURED. That is the gap
    bounded screening resolves, and it is the reason the verdict is REQUIRES_MEASUREMENT rather than ELIGIBLE. AD1 is
    also not in any binary -- its patch is written against engine base a8c99e07 and the screening tree's base does
    not carry it (results/starfire/screening-build.md, "Adaptive Drafting (AD1)"). That is recorded as a prerequisite
    step, not used to block.
    """
    max_slots, max_depth, profiles = 64, 16, 4
    cells = 8 * profiles                      # kProfileCells = 4: (slots 1..8) x (profiles 1..4)
    dbl, i64, i32, boolean = 8, 8, 4, 1
    surv = 2 * max_depth * dbl                # surv_num_ + surv_den_
    emwa = 4 * cells * dbl                    # ms_sum_, ms_n_, rows_sum_, rows_n_
    warm = cells * i32
    # The scalars, counted from the patch's member list rather than estimated.
    scalars = (4 * i64                        # windows_, accepts_, changes_, last_change_
               + i64                          # pending_pos_
               + i32                          # slot_
               + 2 * i32                      # pending_T_, pending_slots_
               + dbl                          # pending_ms_
               + i32                          # profile_
               + 2 * i32                      # band_, slots_
               + 3 * boolean)                 # alive_, armed_, pending_valid_
    per_slot_fields = surv + emwa + warm + scalars
    assert per_slot_fields < 4096, (
        f"the patch states sizeof(AdaptiveDraft) < 4096; the analytic per-slot field sum is {per_slot_fields} B")
    # The per-slot UPPER BOUND is the patch's own stated ceiling, which is looser than the field sum: a real struct
    # carries alignment padding the field sum does not model. Using the stated ceiling is the conservative choice.
    per_slot_upper = 4096
    table_bound = max_slots * per_slot_upper + boolean    # AdaptiveDraftTable::slots_[] + on_
    return {
        "persistent_bytes": 0,
        "persistent_source": (
            "patches/starfire/adaptive-drafting/0001-*.patch: AdaptiveDraftTable is a member of QfnEngine "
            "(patch: `basalt::core.AdaptiveDraftTable adapt_;`), which is host-side C++ object storage. It is NOT "
            "a CUDA allocation: the controller 'only changes what is proposed', with 'no CUDA call, no stream, no "
            "event, no synchronization'. The GPU persistent delta is 0 B."),
        "temporary_peak_bytes": 0,
        "temporary_peak_source": (
            "patches/starfire/adaptive-drafting/0001-*.patch: no device allocation is added by the controller; "
            "observe()/observe_ms()/depth() are host arithmetic over the fixed arrays the patch declares."),
        "host_bytes": table_bound,
        "host_source": (
            f"kAdaptiveDraftMaxSlots={max_slots} x per-slot {per_slot_upper} B + {boolean} B for "
            f"AdaptiveDraftTable::on_ = {table_bound} B. THIS IS AN UNVERIFIED UPPER BOUND, NOT A MEASUREMENT. The "
            "per-slot figure is the PATCH'S OWN STATED CEILING 'sizeof(AdaptiveDraft) < 4096' "
            "(patches/starfire/adaptive-drafting/0001-*.patch), which is the conservative upper bound because a "
            "real C++ struct carries alignment padding the field sum does not model, and nothing in this repository "
            "compiles the struct or inspects the target ABI. The analytic field sum is "
            f"{per_slot_fields} B: surv {surv} B (2 x {max_depth} doubles) + EMWA "
            f"{emwa} B (4 x {cells} doubles, kCells = 8 x kProfileCells({profiles}) = {cells}) + warm {warm} B "
            f"({cells} ints) + scalars {scalars} B. Every array is a fixed-size C array and the patch states 'no "
            "heap allocation'; the assert above enforces that the computed field sum stays inside the stated "
            "ceiling, so the two cannot drift apart unnoticed. That cross-check is source-level only; the 262,145 B "
            "figure is not a measurement of the target ABI."),
        "cuda_graph_note": (
            "no graph-capture effect: the controller makes no CUDA call, so it adds nothing to a captured graph. "
            "The recorded graph figure remains the incumbent's "
            f"{GRAPH_HEADROOM_BYTES} B ({GRAPH_HEADROOM_SOURCE})."),
        "host_bound_composition": {
            "kAdaptiveDraftMaxSlots": max_slots,
            "kAdaptiveDraftMaxDepth": max_depth,
            "kAdaptiveProfiles": profiles,
            "kCells": cells,
            "surv_bytes": surv,
            "emwa_bytes": emwa,
            "warm_bytes": warm,
            "scalar_bytes": scalars,
            "per_slot_field_sum_bytes": per_slot_fields,
            "per_slot_upper_bytes": per_slot_upper,
            "table_bound_bytes": table_bound,
            "patch_claim": "sizeof(AdaptiveDraft) < 4096; 'no heap allocation'; '~700 bytes a slot'",
            "patch_source": ("patches/starfire/adaptive-drafting/"
                             "0001-adaptive-drafting-the-STARFIRE-controller-in-the-ser.patch"),
        },
        "per_slot_scaling_note": (
            f"the table is FIXED at {max_slots} slots: AdaptiveDraftTable::in(slot) refuses slot >= "
            f"{max_slots}, so a batch larger than the table allocates nothing extra and is simply not governed. "
            "There is no context-length term and no concurrency term in the bound."),
        "concurrency_note": (
            f"bounded by construction at kAdaptiveDraftMaxSlots={max_slots} slots. The live profile runs 16 slots "
            "(deploy/foxfire/nixos/foxfire.nix `--max-running 16`), well inside the table, and the 20-slot f8-20 "
            "profile is also inside it. kAdaptiveDraftMaxDepth=16 bounds the survival arrays independently of "
            "context length."),
        "unbounded_allocation": False,
        "unknowns": {
            "speculative_verify_scratch_for_the_deeper_drafts": {
                "bytes": None,
                "why_unknown": (
                    "AD1 moves a window's DEPTH, and a deeper draft window implies more verify rows than the "
                    "incumbent depth. The scratch that verify work needs is the companion ledger's UNMEASURED "
                    "`scratch_buffers` line (companion_memory_budget.unmeasured_lines()): no recorded figure exists "
                    "for it, and none is invented here. It is the one dimension of AD1 that could be non-zero on "
                    "the device."),
                "bounded_step": (
                    "the bounded screening run at the controller's own depth ceiling reports the verify scratch it "
                    "takes; that is the measurement the candidate exists to produce, and it is the named gap."),
            },
            # INTEGRATION BLOCKER 1 of 2. Neither of the two gaps below can be closed by a bounded screening run:
            # both are source and toolchain facts about AD1 that do not exist in this repository snapshot. They are
            # therefore stated as blockers on the REQUIRES_MEASUREMENT verdict, and no figure for either is invented.
            "python_policy_growth_unverified": {
                "bytes": None,
                "source_present": (_TOOLS.parent / "work/starfire/basalt/adaptive_drafting_policy.py").is_file(),
                "verification_status": "INTEGRATION_BLOCKER -- policy growth unverified",
                "why_unknown": "Presence of work/starfire/basalt/adaptive_drafting_policy.py cannot establish runtime use or growth bounds.",
                "bounded_step": "INTEGRATION BLOCKER: verify bounded growth or prove the serving binary excludes the Python reference.",
            },
            "host_struct_abi_padding_unverified": {
                "bytes": None,
                "verification_status": "INTEGRATION_BLOCKER -- target ABI never inspected",
                "why_unknown": (
                    "The C++ patch's declared fields sum to 1483 B, but nothing in this repository compiles the C++ "
                    "struct or inspects the target ABI's sizeof(AdaptiveDraft). The 4096 B per-slot figure is the "
                    "PATCH'S OWN STATED CEILING, used here as a conservative upper bound; alignment and padding are "
                    "unverified and no measured struct size exists anywhere in this repository. Consequently the "
                    "262,145 B table bound (64 slots x the < 4096 ceiling, plus one bool) is an UNVERIFIED UPPER "
                    "BOUND and NOT A MEASUREMENT, and it may not be quoted as one."),
                "bounded_step": (
                    "INTEGRATION BLOCKER, not a screening run: a build-toolchain check must establish "
                    "sizeof(AdaptiveDraft) for the target build. No such compilation or measurement is performed by "
                    "this module, and no GPU run establishes it either."),
            },
        },
    }


# ------------------------------------------------------------------------------------------- the verdicts


def _fits_headroom(bytes_: int) -> bool:
    """Does a device-side bound fit the recorded headroom? Zero always does; a positive bound must be <= the reserve.

    The reserve is the free VRAM floor the f8h profile keeps (`--vram-reserve-mib 128`, foxfire.nix). A candidate
    whose device-side bound is zero -- because it allocates nothing, or because its request is per-launch dynamic
    shared memory that is freed at kernel end -- trivially fits. A positive device-side bound must fit the reserve.
    """
    if bytes_ <= 0:
        return True
    return bytes_ <= VRAM_RESERVE_BYTES


def _bounds_finite(rec: dict) -> bool:
    """Every numeric dimension must be finite: no NaN, no inf, no negative byte count."""
    for key in ("persistent_allocation_delta", "temporary_peak_allocation_delta", "host_memory_delta"):
        v = rec[key]
        if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) or v < 0:
            return False
    return True


def _record(cid: str, label: str, bounds: dict, gate: str, gate_source: str, verdict: str,
            reasons: list, unknowns: dict, extra: dict | None = None) -> dict:
    """One candidate's admission record. Every field the task names, and every bound's source, in one place."""
    rec = {
        "candidate": cid,
        "label": label,
        "gate": gate,
        "gate_source": gate_source,
        "default_off_confirmed": True,
        "persistent_allocation_delta": bounds["persistent_bytes"],
        "persistent_allocation_delta_source": bounds["persistent_source"],
        "temporary_peak_allocation_delta": bounds["temporary_peak_bytes"],
        "temporary_peak_allocation_delta_source": bounds["temporary_peak_source"],
        "host_memory_delta": bounds["host_bytes"],
        "host_memory_delta_source": bounds["host_source"],
        "cuda_graph_allocation_implications": bounds.get(
            "cuda_graph_note", "no graph-capture effect is modelled by this candidate"),
        "per_slot_scaling": bounds.get("per_slot_scaling_note",
                                       "no per-slot term: the candidate's objects are per-launch or per-call"),
        "concurrency_and_context_constraints": bounds.get(
            "concurrency_note", "no concurrency or context-length term in any bound"),
        "required_baseline_headroom": {
            "vram_reserve_mib": VRAM_RESERVE_MIB,
            "vram_reserve_source": f'{FOXFIRE_NIX} `--vram-reserve-mib` "128" on the f8h profile',
            "batch_window_graph_mib": round(GRAPH_HEADROOM_MIB, 1),
            "batch_window_graph_source": GRAPH_HEADROOM_SOURCE,
            "device_bound_bytes": bounds["temporary_peak_bytes"],
            "fits_recorded_headroom": _fits_headroom(bounds["temporary_peak_bytes"]),
        },
        "unknown_or_unverified_allocations": unknowns,
        "unknown_count": len(unknowns),
        "unbounded_allocation_present": bounds["unbounded_allocation"],
        "verdict": verdict,
        "reasons": reasons,
        "evidence_class": CLASS,
        "claims_a_measurement": False,
    }
    if extra:
        rec.update(extra)
    return rec


def build_records() -> dict:
    """The seven in-scope records plus B01's excluded record, keyed by candidate id."""
    recs = {}

    s1 = s1_bounds()
    recs["S1"] = _record(
        "S1", "GDN narrow verify window (MAXT bucket)", s1,
        "--exp gdn_rec_narrow=1 (default 0, off)",
        "patches/starfire/basalt-sglang/0001-gdn-rec-narrow-verify-window.patch; "
        "results/starfire/screening-build.md S1 'Behavior when off: Byte-identical to pristine bucketing'",
        VERDICT_ELIGIBLE,
        ["gate default-off confirmed",
         "every memory dimension's upper bound is 0 B and each is cited to gdn_rec_narrow.rec_rows, which is "
         "identical under both bucketings over the whole 1..KDEC_MAX_T domain",
         "no unbounded allocation: the only new object is one STATIC kernel instantiation at MAXT=3",
         "0 B fits every recorded headroom trivially"],
        s1["unknowns"],
        extra={"instantiation_note": s1["instantiation_note"],
               "dead_tokens_removed_total": s1["dead_tokens_removed_total"],
               "rec_rows_identical_under_both": s1["rec_rows_identical_under_both"]})

    s2 = s2_bounds()
    recs["S2"] = _record(
        "S2", "QSA verify deep stage", s2,
        "--exp qsa_verify_deep_stage=1 (default 0, off)",
        "patches/starfire/basalt-sglang/0003-qsa-verify-deep-stage.patch; "
        "results/starfire/screening-build.md S2 'Behavior when off: Wide arm uses VSTG_WIDE = 1 staging (pristine)'",
        VERDICT_MEASURE,
        ["gate default-off confirmed",
         "the analytical upper bound on the dynamic-smem request is established from qsa_verify_stage.vsmem_bytes "
         f"({s2['temporary_peak_bytes']} B at the widest staged depth) and is finite and cited",
         "no unbounded allocation: VSmem is per-launch dynamic shared memory, freed at kernel end",
         "BUT two named device gaps remain, and they are the gaps bounded screening exists to resolve: whether the "
         ">48 KiB opt-in request is GRANTED (qsa_verify_stage.OPT_IN_FLOOR, qsa_dec_attn_body.inc:1136) and what "
         "occupancy the larger request leaves. Neither is a missing production measurement; both are answered by "
         "the bounded kernel harness the qualification ladder already budgets."],
        s2["unknowns"],
        extra={"opt_in_note": s2["opt_in_note"], "wide_arm_with_flag": s2["wide_arm_with_flag"],
               "opt_in_floor_bytes": s2["opt_in_floor_bytes"]})

    s3 = s3_bounds()
    recs["S3"] = _record(
        "S3", "NVFP4 low-M gate/up host bound (rows-2, one token)", s3,
        "--exp gu_lowm40=1 (default 0, off)",
        "patches/starfire/basalt-sglang/0002-gu-lowm40-nvfp4-rows2-one-token.patch; "
        "results/starfire/screening-build.md S3 'Behavior when off: Host bound cap_entries <= 1 added to the NVFP4 "
        "type-40 branch; off by default'",
        VERDICT_ELIGIBLE,
        ["gate default-off confirmed",
         "every memory dimension's upper bound is 0 B: the candidate NARROWS a host bound "
         f"(gu_lowm40.GU_ROWS2_BOUND {_S3.GU_ROWS2_BOUND} -> gu_lowm40.GU_LOWM40_BOUND {_S3.GU_LOWM40_BOUND}), and "
         "the admitted arm is a strict subset of the pristine arm's",
         "no unbounded allocation: a smaller grid is not a memory delta",
         "0 B fits every recorded headroom trivially"],
        s3["unknowns"],
        extra={"grid_note": s3["grid_note"]})

    s4 = s4_bounds()
    recs["S4"] = _record(
        "S4", "pair tile weight-ring depth 3", s4,
        "--exp pair_ring=N (default 2; only N == 3 changes anything)",
        "patches/starfire/basalt-sglang/0004-pair-tile-ring-depth.patch; "
        "results/starfire/screening-build.md S4 'Behavior when off: Twelve kernel instantiations present; ring "
        "depth is runtime-selected, default 2'",
        VERDICT_MEASURE,
        ["gate default-off confirmed (pair_ring.gate_value resolves anything but exactly 3 to the pristine depth)",
         "the analytical upper bound on the dynamic-smem request is established from pair_ring.smem_bytes at the "
         f"deep depth over every compiled shape. TWO figures are reported and they are different quantities: the "
         f"GATE-ACCEPTED maximum {s4['gate_accepted_maximum_bytes']} B is the largest request "
         f"pair_ring.pair_supported takes at the deep depth, and the SOURCE-DERIVED maximum "
         f"{s4['source_derived_maximum_bytes']} B is the largest the six-case model computes at all. The widest "
         f"modelled shape is OVER the engine's own pair_ring.SMEM_CAP ({_S4.SMEM_CAP} B) by "
         f"{s4['over_cap_at_deep_bytes']} B and is REFUSED by pair_ring.pair_supported at the deep depth, so it is "
         "not a reachable request. Neither figure is hidden by reporting only the other, and neither is a "
         "measurement.",
         "no unbounded allocation: the extra slot is per-launch dynamic shared memory, freed at kernel end",
         "the escalation's `6,272 + 3 * 38,400` = 121,472 B figure was CHECKED AGAINST THE SOURCE AND REJECTED: no "
         "slot_bytes value pair_ring's six-case model produces is 38,400 B (a 38,400 B slot needs pair_sb = 240 B, "
         "and the widths pair_ring records are 72/110/136/144/176/210/256/272 B), and no modelled case equals "
         "121,472 B. It is recorded under escalation_figure_checked_and_rejected rather than adopted, because "
         "adopting it would publish a bound with no source behind it.",
         "STRUCTURAL GAP, and it is why this is REQUIRES_MEASUREMENT and not ELIGIBLE: S4 has never been "
         "ENGINE-BUILT (standalone nvcc object; screening binary only, not the S-track binary), so its footprint "
         "has never existed inside an engine. The build is the first bounded step and it resolves the gap, so "
         "BLOCKED would be wrong -- there is no structural impossibility, only an un-built artifact."],
        s4["unknowns"],
        extra={"narrowed_shapes": s4["narrowed_shapes"], "instantiation_note": s4["instantiation_note"],
               "cap_headroom_bytes": s4["cap_headroom_bytes"], "over_cap_at_deep_bytes": s4["over_cap_at_deep_bytes"],
               "bound_of_shapes_the_gate_takes": s4["bound_of_shapes_the_gate_takes"],
               "bound_of_shapes_the_gate_takes_source": s4["bound_of_shapes_the_gate_takes_source"],
               "source_derived_maximum_bytes": s4["source_derived_maximum_bytes"],
               "source_derived_maximum_source": s4["source_derived_maximum_source"],
               "gate_accepted_maximum_bytes": s4["gate_accepted_maximum_bytes"],
               "gate_accepted_vs_source_derived_note": s4["gate_accepted_vs_source_derived_note"],
               "grant_check_request_bytes": s4["grant_check_request_bytes"],
               "grant_check_request_bytes_source": s4["grant_check_request_bytes_source"],
               "grant_check_request_bytes_provenance_note": s4["grant_check_request_bytes_provenance_note"],
               "grant_check_figure_note": s4["grant_check_figure_note"],
               "non_matching_ladder_figure": s4["non_matching_ladder_figure"],
               "escalation_figure_checked_and_rejected": s4["escalation_figure_checked_and_rejected"],
               "cases": s4["cases"]})

    b07 = b07_bounds()
    recs["B07"] = _record(
        "B07", "HC scratch span accounting", b07,
        "BASALT_QWEN4_HC_SCRATCH_AUDIT=1 / --exp hc_scratch_report=1 (default unset/off)",
        "patches/starfire/engine/0001-qwen4exp-STARFIRE-B07-hc-scratch-span-accounting.patch; "
        "results/starfire/screening-build.md B07 'Behavior when off: Default unset; no numerical change "
        "(reporting only)'",
        VERDICT_ELIGIBLE,
        ["gate default-off confirmed (unset -> false)",
         "persistent delta is 0 B BY CONSTRUCTION: the spans the candidate reports are incumbent memory "
         "(scratch_accounting.SPANS), not new; it reuses nothing and resizes nothing",
         f"the only nonzero dimension is the host-side reporting overhead, bounded at {b07['host_bytes']} B from "
         f"{len(_B07.HC_READ_WRITES) + len(_B07.HC_READ_READS)} span-entry names",
         "no unbounded allocation: layout_fits is a pure predicate over spans the reader already has",
         "the bound fits every recorded headroom trivially"],
        b07["unknowns"],
        extra={"spans_reported": b07["spans_reported"]})

    b10 = b10_bounds()
    recs["B10"] = _record(
        "B10", "duplicate BF16 hyper-connection rows (investigation)", b10,
        "--exp hc_dup_report=1 / --exp hc_dup_drop=1 (both default 0)",
        "patches/starfire/engine/0002-qwen4exp-STARFIRE-B10-duplicate-bf16-hc-row-accounting.patch; "
        "results/starfire/screening-build.md B10 'Behavior when off: Default 0; no numerical change (reporting only)'",
        VERDICT_ELIGIBLE,
        ["gate default-off confirmed on BOTH arms (hc_dup_report and hc_dup_drop; "
         "results/starfire/all-off-config-comparison.md: `dropped` is always false with the flag unset)",
         "the REPORT arm -- the arm this investigation screens -- has a 0 B delta on every device dimension: it "
         "counts a registry the engine already holds and discards no pointer",
         "the DROP arm's bound is stated as a FORMULA (hc_rows.HC_BF16_ROW_BYTES x the inject-row bound) because "
         "the row count is not a recorded constant; it removes bytes, so its persistent delta is <= 0",
         "no unbounded allocation on either arm",
         "the bound fits every recorded headroom trivially"],
        b10["unknowns"],
        extra={"drop_arm_bound_formula": b10["drop_arm_bound_formula"],
               "drop_arm_bound_bytes": b10["drop_arm_bound_bytes"],
               "recorded_duplication": b10["recorded_duplication"],
               "structural_note": (
                   "the RESIDENCY question is the investigation's subject, not a blocker: "
                   "docs/NATIVE_ARTIFACT_INSPECTION.md records it as [U] 'a question for the first load', and "
                   "hc_dup_report=1 answers it from load-time log lines. That is precisely a bounded measurement, "
                   "so it does not block admission.")})

    ad1 = ad1_bounds()
    recs["AD1"] = _record(
        "AD1", "adaptive drafting controller", ad1,
        '--exp adapt_draft=1 (default 0, off; latched at init_slots)',
        "patches/starfire/adaptive-drafting/0001-adaptive-drafting-the-STARFIRE-controller-in-the-ser.patch, "
        'exp_flag("adapt_draft", 0); the patch\'s own "Default off behaviour" paragraph',
        VERDICT_MEASURE,
        ["gate default-off confirmed (adaptive_draft_on() reads exp_flag(\"adapt_draft\", 0.0); every block is "
         "skipped when it is off and own_window is byte-identical to baseline)",
         f"the HOST bound is analytic and finite: {ad1['host_bytes']} B over {ad1['host_bound_composition']['kAdaptiveDraftMaxSlots']} "
         "fixed slots, computed from the patch's own fixed-array sizes with no heap allocation, and cross-checked "
         "against the patch's stated 'sizeof(AdaptiveDraft) < 4096'. It is an UNVERIFIED UPPER BOUND and not a "
         "measurement: 64 slots x the < 4096 ceiling + 1 bool = 262,145 B.",
         "no unbounded allocation on the host: AdaptiveDraftTable::in() refuses any slot >= kAdaptiveDraftMaxSlots, "
         "so a larger batch allocates nothing extra",
         "INTEGRATION BLOCKER 1: verify policy growth or establish that the Python reference is excluded from the serving process.",
         "INTEGRATION BLOCKER 2: the target ABI's sizeof(AdaptiveDraft) has never been inspected. The per-slot "
         "figure is the patch's own stated '< 4096' ceiling, alignment and padding are unverified, and this "
         "repository records no struct size for it. The 262,145 B table bound is therefore an unverified upper "
         "bound, not a measurement.",
         "NAMED GAP that bounded screening DOES resolve, and it is the device side: a deeper draft window implies "
         "more verify rows, and the scratch that verify work needs is the companion ledger's UNMEASURED "
         "`scratch_buffers` line. That gap alone would not be sufficient for ELIGIBLE while the two blockers above "
         "stand.",
         "STRUCTURAL CAVEAT recorded, not used to block: AD1 is not in any binary -- its patch is written against "
         "engine base a8c99e07 and the screening tree's base does not carry it "
         "(results/starfire/screening-build.md 'Adaptive Drafting (AD1)', hypothesis-level exclusion). The "
         "admission here is about the memory the controller WOULD introduce; applying the patch is a separate, "
         "prerequisite step."],
        ad1["unknowns"],
        extra={"host_bound_composition": ad1["host_bound_composition"],
               "integration_blockers": [
                   "python_policy_growth_unverified: work/starfire/basalt/adaptive_drafting_policy.py runtime allocations unverified",
                   "host_struct_abi_padding_unverified: the target ABI's sizeof(AdaptiveDraft) has never been "
                   "inspected, so 262,145 B is an unverified upper bound and not a measurement",
               ],
               "source_verification_note": (
                   "AD1's 262,145 B is the conservative table ceiling (64 * 4096 + 1), an UNVERIFIED UPPER BOUND "
                   "and not the measured sizeof(AdaptiveDraftTable). The 1,483 B field sum is a source-level "
                   "composition cross-check, not an ABI measurement. Two integration blockers stand on this "
                   "verdict: the unverified Python policy growth and the unverified ABI/padding. Neither is closable by "
                   "a screening run; see their listed unknowns and bounded_steps."),
               "cuda_graph_allocation_implications": ad1["cuda_graph_note"]})

    # B01: excluded, and the exclusion is stated with the gate's own verdict read rather than recomputed.
    recs["B01"] = b01_companion_verdict()

    for cid, rec in recs.items():
        assert rec["verdict"] in VERDICTS, f"{cid}: verdict {rec['verdict']!r} is outside {VERDICTS}"
        if cid != "B01":
            assert _bounds_finite(rec), f"{cid}: a memory bound is not finite or is negative"
    return recs


# ------------------------------------------------------------------------------------------- the anti-circularity property

FORBIDDEN_AS_A_REASON = (
    "no measured", "not measured, therefore", "refuses because unmeasured", "refused because unmeasured",
    "production measurement is missing", "no GPU measurement", "cannot be admitted because it is unmeasured",
)
"""Phrases a circular refusal would take. None may appear as a REASON for a non-EXCLUDED verdict.

A named measurement GAP is allowed and expected -- that is what REQUIRES_MEASUREMENT is for -- but a gap is stated
as "this bounded step resolves X", never as "refused because X was not measured".
"""


def anti_circularity_report() -> dict:
    """Check emitted reason strings; this lexical check is not a semantic proof of a verdict."""
    recs = build_records()
    offenders = {}
    for cid, rec in recs.items():
        if rec["verdict"] == VERDICT_EXCLUDED:
            continue
        # Scan the verdict and every declared reason exactly, without an occurrence threshold. Bounded-step
        # citations and explanatory comments are not reasons. Unknowns remain explicit under their own contract.
        for r in [rec["verdict"], *rec["reasons"]]:
            low = r.lower()
            hit = [f for f in FORBIDDEN_AS_A_REASON if f in low]
            if hit:
                offenders.setdefault(cid, []).append({"reason": r, "forbidden_phrase": hit})
    return {
        "check_scope": "emitted verdict and per-candidate reason strings; no source-wide phrase-count threshold",
        "limitation": "lexical phrase checking does not establish that a verdict's reasoning is non-circular",
        "class": CLASS,
        "rule": ("a candidate must not be blocked merely because production GPU measurement is missing; that would "
                 "make bounded measurement-only screening impossible"),
        "forbidden_phrases": list(FORBIDDEN_AS_A_REASON),
        "offenders": offenders,
        "clean": not offenders,
        "verdicts": {cid: rec["verdict"] for cid, rec in recs.items()},
        "every_non_excluded_candidate_has_a_bound_or_a_named_step": {
            cid: {"verdict": rec["verdict"], "gaps": sorted(rec["unknown_or_unverified_allocations"]),
                  "each_gap_has_a_bounded_step": all(
                      v.get("bounded_step") for v in rec["unknown_or_unverified_allocations"].values())}
            for cid, rec in recs.items() if rec["verdict"] != VERDICT_EXCLUDED
        },
    }


# ------------------------------------------------------------------------------------------- the report


def report() -> dict:
    """Everything, as one JSON-shaped dict, so a caller can record it without re-deriving anything."""
    recs = build_records()
    return {
        "class": CLASS,
        "claims_a_measurement": False,
        "gpu_used": False,
        "cpu_only": True,
        "verdicts_allowed": list(VERDICTS),
        "in_scope": list(IN_SCOPE),
        "excluded": list(EXCLUDED),
        "dimensions": list(DIMENSIONS),
        "headroom": {
            "vram_reserve_mib": VRAM_RESERVE_MIB,
            "vram_reserve_source": (f'{FOXFIRE_NIX} `--vram-reserve-mib` "128" '
                                    "(f8h profile and every profile in the file)"),
            "batch_window_graph_mib": round(GRAPH_HEADROOM_MIB, 1),
            "batch_window_graph_bytes": GRAPH_HEADROOM_BYTES,
            "batch_window_graph_source": GRAPH_HEADROOM_SOURCE,
        },
        # Preserve explicit nulls for unavailable B01 estimates. All eight keys are present, but a null is not
        # an assessment or a completed bound. In-scope bounds are checked separately against recorded headroom.
        "decision_table": {cid: {d: recs[cid][d] for d in DIMENSIONS} for cid in CANDIDATES},
        "candidates": recs,
        "b01_companion_verdict_unchanged": {
            "allowed": recs["B01"]["gate_allowed"],
            "class": recs["B01"]["gate_class"],
            "source": ("results/starfire/companion/admission.json, read via "
                       "companion_memory_budget.gate_before_gpu_allocation()"),
            "statement": ("B01 is EXCLUDED from this operation and its companion admission verdict is UNCHANGED at "
                          "allowed=false. The screening configuration must not carry the companion."),
        },
        "anti_circularity": anti_circularity_report(),
        "authorization_note": (
            "an ELIGIBLE_FOR_BOUNDED_SCREENING verdict is a statement about the size and shape of what would be "
            "run. It is NOT a licence to run: GPU execution of ANY candidate is refused by "
            "results/starfire/manifests/starfire-patches.sha256.json, blocked_pending_gpu_authorization (ids B01, "
            "ALL), an authorization boundary this module does not touch."),
        "measured": None,
    }


if __name__ == "__main__":
    import argparse
    import json

    ap = argparse.ArgumentParser(description="STARFIRE S0.7: per-candidate memory admission (derived, not measured)")
    ap.add_argument("cmd", choices=("report", "verdicts", "anti-circularity"), nargs="?", default="report")
    ap.add_argument("--json", help="write the output document here")
    ap.add_argument("--candidate", choices=CANDIDATES, help="print one candidate's record")
    a = ap.parse_args()

    if a.candidate:
        out = build_records()[a.candidate]
    elif a.cmd == "verdicts":
        out = {cid: r["verdict"] for cid, r in build_records().items()}
    elif a.cmd == "anti-circularity":
        out = anti_circularity_report()
    else:
        out = report()

    text = json.dumps(out, indent=1, sort_keys=True, default=str)
    print(text)
    if a.json:
        pathlib.Path(a.json).write_text(text + "\n")
