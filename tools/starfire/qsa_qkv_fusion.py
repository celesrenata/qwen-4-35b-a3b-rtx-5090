#!/usr/bin/env python3
"""STARFIRE S5-ANALYSIS: the MISSING fused QSA Q/K/V projection in work/starfire/basalt -- is it worth building?

EVIDENCE CLASS: MODEL, NOT MEASUREMENT. This computes byte counts, launch counts and shared-memory / register
budget arithmetic from constants recorded in this repository's documents and patches. It carries NO durations,
NO speedup claim and NO claim that fusion is faster. Fusion is assumed nothing; every quantity below that could
make fusion lose (occupancy loss from a larger shared-memory request, register pressure of a wider kernel, the
fallback shapes) is computed and reported alongside the quantities that could make it win.

WHAT WAS INVESTIGATED (the dispatch):
  Strata PR #8684 (Niko1221/Strata, CLOSED unmerged, head 29a5b4ab, review bundle
  recon/starfire-s0.2/reviews/Niko1221__Strata-PR8684.json) adds
  `dense_i8_tc_q8_multi_mmvq`: one launch computes 2 or 3 Q8_0 INT8 tensor-core projections that share one
  quantized activation, gated on T <= 8, n_in % 512 == 0 and all weights native_type 8, with a bitwise-parity
  test against the separate calls in its own test file. Strata wires it for GDN QKV+Z and for QSA Q+K+V.

  The six-item audit recorded in patches/starfire/basalt-sglang/README.md found Basalt item 2 ("fused QSA
  Q + K + V") as NOT a pair call: record_qsa.cpp issues Q, K and V as three separate dense_proj calls on three
  PDL streams. That is the missing fusion this file analyses.

WHY NO PATCH IS PROPOSED YET (the dispatch's own constraint):
  "Do not assume fusion is inherently faster." This model quantifies the trade in BOTH directions and lands on
  "not measurable on this host; a GPU window is required before any kernel is written". Concretely:
    - weight traffic: fusion saves ZERO weight bytes. The three matrices are read once per layer either way;
      fusion only removes the RE-DUPLICATED x_q8_1 activation reads (small) and launch overhead.
    - launch overhead: 2 launches removed per QSA layer per window. Per-launch cost is a GPU quantity
      (graph-replay launch gaps are not the same as stream launch gaps); no number here claims one.
    - shared memory: the Basalt-side fused kernel (a dense_tc-style pair/triple kernel sized like
      dense_tc_pair_kernel) needs 2-3 weight tiles resident. At the kA3b widths that is 73.7 KiB for a pair and
      102.1 KiB for the Q+K+V triple -- the triple is OVER the 99 KiB cap that dense_tc_pair_kernel itself uses
      at n_in 2048 int8-row (pair_ring.py's own kMoe/kA3b int8-row row: depth 3 is over by 3,200 B). A
      Q+K+V fusion at these widths therefore CANNOT be a straight copy of the pair kernel; it needs either the
      Q4_K/GGUF weight format (fits) or a new kernel shape (unproven).
    - register pressure / occupancy: the triple's accumulator and staging footprint is wider than the pair's;
      the pair kernel already runs at one block per SM (`occ == 1` is the branch condition the patch's DB
      upgrade tests, 0004-pair-tile-ring-depth.patch). The occupancy cost of the deeper request is a GPU
      question (already recorded as blocked for S4; the same question applies here with a larger request).
    - Strata's own numbers are not a Basalt prediction: its 30.1K @ 32K / 1,163 tok/s headline is for Strata's
      engine, not Basalt's, and its fusion is Q8_0-only with a bitwise-parity fallback.

PAIR-RING-DEPTH CANDIDATE (S4) STAYS INDEPENDENT:
  The dispatch says to keep the pair-ring-depth candidate as an independent experiment. It is
  patches/starfire/basalt-sglang/0004-pair-tile-ring-depth.patch (--exp pair_ring=3), modelled in
  tools/starfire/pair_ring.py. NOTHING in this file touches it: the QSA path is not a pair call, so S4's
  kernel is not on the QSA projection path at all, and this analysis adds no flag, no patch and no gate.

STRATA OPTIMIZATIONS ALREADY PRESENT IN FOXFIRE -- NOT REIMPLEMENTED:
  Per the six-item audit (README table), five of Strata #8684's six safe-tier concepts already exist in
  Basalt: fused GDN QKV+Z (dense_tc_pair), double-buffered INT8 TC GEMV (dense_sk_mma_kernel and the pair
  kernel's ring), PDL weight prefetch (pdl.hpp, dense_tc_l2_prefetch, hc_pf_next, head_pf), shared-memory QSA
  block scoring (qsa_select.cu variants) and the compact GDN scan (gdn_window.cu). This file proposes NONE of
  them. The only thing it analyses is the one gap the audit recorded: the QSA Q/K/V projection fusion.
"""
from __future__ import annotations

# ---------------------------------------------------------------- constants, each with its source in this repo

# Qwen4-35B-A3B geometry (docs/ARCHITECTURE.md, docs/HAWKEYE_ALLOCATION.md section "Geometry",
# patches/starfire/basalt-sglang/README.md six-item audit):
N_EMBD = 2048          # hidden
N_QSA_LAYERS = 10      # every 4th of 40 layers is full attention (docs/HAWKEYE_ALLOCATION.md)
NH = 16                # Q heads
NKV = 2                # KV heads
HD = 256               # head dim
# QSA projection shapes, per QSA layer (docs/phoenix/QSA_RESTORE.md: "attn_q 8192x2048, attn_k 512x2048,
# attn_v 512x2048"; docs/ARCHITECTURE.md: q_proj is 8192x2048, the extra half over 16x256 is plausibly the
# sigmoid output gate [H]):
N_OUT_Q = 8192         # NH * 2 * HD: the query AND its output gate, one matrix
N_OUT_K = NKV * HD     # 512
N_OUT_V = NKV * HD     # 512
# The three projections share the same quantized activation x_q8_1 (n_in = N_EMBD, quantized once per window).
# Weight formats on the two packs of record:
#   R0M-KV: all 270 dense projections as INT8 rows, one FP32 scale per output row (docs/phoenix/QSA_RESTORE.md:
#           meta.dense_i8, 1,420,887,040 bytes total; the QSA family is 40 tensors = 27.26M params/layer).
#           int8-row weight bytes per matrix = n_out * (n_in + 4)  (codes [out][in] + FP32 scale per row).
#   R0/Q6_K packs: QSA projections Q6_K (docs/TENSOR_INVENTORY.md: "QSA projections ... Q6_K"). Q6_K is 256 B
#           per 256-value super-block + 12 B scales per block... recorded here only as "GGUF block format,
#           NOT modelled byte-exactly"; the int8-row arm is the one the analysis quantifies, because that is
#           the production pack (R0M-KV) and the one Strata's fusion targets (native_type == 8 -> Q8_0 rows;
#           Basalt's int8-row form is kNativeI8Row = 1001, same [out][in]+scale-per-row layout, 256 B per
#           256 values per pair_ring.py's SB_BYTES table).
INT8_ROW_SCALE_BYTES_PER_ROW = 4          # one FP32 scale per output row (QSA_RESTORE.md)
# Activation: x_q8_1 rows, block_q8_1 = 256 values -> 256 int8 codes + 1 fp32 scale + 8 B padding? Basalt's
# block_q8_1 is d + 4 bytes of scale per 256 (ggml layout: qs super-block of 256 = 256 B + 8 B (2 fp16) per
# pair_ring.py's SB_BYTES 1001 entry = 256 per 256 values + 1 fp32 scale per row is the WEIGHT side).
# For the activation side only the ROW COUNT matters for the re-read argument below; bytes per row are the
# same in both arms and cancel in the delta, so they are deliberately not modelled.

# The pair kernel's shared-memory constants, from tools/starfire/pair_ring.py (transcribed there from
# dense_tc.cu; reused here rather than re-derived). Import works both as a package (tests put tools/ on
# sys.path) and as a plain module (the `python tools/starfire/qsa_qkv_fusion.py` CLI run puts tools/starfire
# on sys.path through the script's own directory):
try:
    from .pair_ring import (  # noqa: F401  (re-exported for the tests)
        K_MAX_COLS,
        RED_BYTES_PER_BUF,
        GRID_BYTES,
        SMEM_CAP,
        slot_bytes,
        smem_bytes,
        is_lq,
        K_NATIVE_I8_ROW,
        shape_widths,
        SHAPES,
    )
except ImportError:  # pragma: no cover - the CLI run
    from pair_ring import (  # noqa: F401
        K_MAX_COLS,
        RED_BYTES_PER_BUF,
        GRID_BYTES,
        SMEM_CAP,
        slot_bytes,
        smem_bytes,
        is_lq,
        K_NATIVE_I8_ROW,
        shape_widths,
        SHAPES,
    )

RING_PAIR = 2          # dense_tc_pair_kernel's ring depth today (pair_ring.py RING_DEFAULT)
# A hypothetical Q+K+V triple kernel would hold three weight tiles per block instead of the pair's two.
# The honest model is: triple smem = base + 3 slots of the LARGEST of the three tiles (the pair kernel's
# slot is max(tb0, tb1); a triple kernel's slot would be max(tb_q, tb_k, tb_v) -- but Q's tile is the SAME
# shape class as K/V's here, 16 rows of n_in/256 super-blocks, so the max is over the three formats).

# Decode window row counts: solo window T = 1..8 (kVerifySegMaxT = 8, verify_kernels.hpp:27 via
# docs/FOXFIRE_DISPATCH_PATH_AUDIT.md); batch windows R = 2..18 (same source). The per-layer projection is
# issued once per window regardless of T (the kernel's grid carries R).

# ---------------------------------------------------------------- the arithmetic


def int8_row_weight_bytes(n_out: int, n_in: int = N_EMBD) -> int:
    """One int8-row matrix's device bytes: codes [out][in] + one FP32 scale per output row."""
    return n_out * (n_in + INT8_ROW_SCALE_BYTES_PER_ROW)


def qsa_qkv_weight_bytes() -> dict:
    """The three QSA projection matrices of ONE layer, int8-row form (R0M-KV)."""
    q = int8_row_weight_bytes(N_OUT_Q)
    k = int8_row_weight_bytes(N_OUT_K)
    v = int8_row_weight_bytes(N_OUT_V)
    return {"attn_q": q, "attn_k": k, "attn_v": v, "total": q + k + v,
            "kib_total": round((q + k + v) / 1024, 1),
            "mib_all_10_layers": round(10 * (q + k + v) / (1024 * 1024), 1)}


def weight_traffic_delta_bytes() -> dict:
    """What fusion can and cannot save in weight traffic, per QSA layer per window.

    FUSION SAVES ZERO WEIGHT BYTES. Both arms read every matrix's codes exactly once per layer per window:
    a decode window's GEMV is weight-bound, each weight byte is touched once, and splitting the work across
    three launches does not make a launch read its own matrix twice. The ONLY traffic a fusion removes is the
    re-read of the shared quantized activation x_q8_1: today the three launches each read it from global
    memory (the pair kernel's design reads x from L1 across its tiles -- the `pair_terms_xr` XR path and the
    `q8_1 columns are read through L1` comment in dense_tc.cu's header, recorded in
    patches/starfire/basalt-sglang/0004-pair-tile-ring-depth.patch's context lines). Whether the 2nd and 3rd
    launch's x reads HIT in L2 depends on x's size and on what ran in between: a GPU quantity. The model
    bounds it: x_q8_1 is R rows of n_in values; at R = 1 and int8 codes that is ~2 KiB, which is L1-resident
    for the second launch if nothing evicts it -- so the removable traffic is bounded by
    2 * rows * row_bytes per layer per window, and the weight traffic is unchanged.
    """
    # bounded, not measured: rows 1..18, one row is N_EMBD int8 codes + 1 fp32 scale per 256 (bound the row
    # at n_in + n_in/64 bytes, deliberately generous):
    def row_bytes():
        return N_EMBD + N_EMBD // 64
    removable_per_layer = {
        "rows_1": 2 * 1 * row_bytes(),
        "rows_8": 2 * 8 * row_bytes(),
        "rows_18": 2 * 18 * row_bytes(),
    }
    return {
        "weight_bytes_saved_by_fusion": 0,
        "weight_bytes_read_per_layer_per_window": qsa_qkv_weight_bytes()["total"],
        "removable_x_reread_bytes_per_layer_per_window_bound": removable_per_layer,
        "note": ("the bound is 2 re-reads (the 2nd and 3rd launches) of one x_q8_1 row set; whether those "
                 "reads miss L2 on the device is a GPU quantity and is NOT claimed here"),
    }


def launches_removed_per_window() -> dict:
    """Launch-count arithmetic only. No per-launch cost is claimed -- that is a GPU quantity."""
    return {
        "today": {"q": 1, "k": 1, "v": 1, "per_layer": 3, "all_10_layers": 30},
        "fused_triple": {"per_layer": 1, "all_10_layers": 10},
        "removed_per_window": 20,
        "caveat": ("the three calls run on THREE PDL streams (README six-item audit item 2): under PDL the "
                   "second launch's prologue overlaps the first's tail, so the removable cost is the "
                   "non-overlapped part of two launch gaps, not two full launch costs. What that part is on "
                   "an RTX 5090 inside a captured graph is exactly what no CPU model can say"),
    }


# ---------------------------------------------------------------- the shared-memory / occupancy side

def triple_smem_bytes(n_in: int, types: tuple) -> dict:
    """A hypothetical dense_tc-style Q+K+V kernel's dynamic shared-memory request, modelled on
    dense_tc_pair_kernel's expression (pair_ring.py smem_bytes) with three slots instead of two:
        base (128 + warp-sum planes + IQ3_S grid) + 3 * slot_bytes(max of the three tiles).
    The slot is the LARGEST of the three matrices' tiles (the pair kernel takes max(tb0, tb1); a triple
    kernel's natural extension is max over all three -- and here all three are the same shape class, so the
    max is over the formats alone).
    """
    sb = max(slot_bytes(t, t, n_in) for t in types)
    base = 128 + RED_BYTES_PER_BUF + GRID_BYTES
    total = base + 3 * sb
    return {"slot_bytes": sb, "base": base, "total": total, "kib": round(total / 1024, 1),
            "fits_cap_99k": total <= SMEM_CAP, "over_cap_by_bytes": max(0, total - SMEM_CAP)}


def triple_admission() -> dict:
    """Which weight formats admit a 3-slot triple kernel at the kA3b width (n_in 2048), against the same
    99 KiB cap the pair kernel uses (SMEM_CAP = 99 * 1024, dense_tc.cu:1630 via pair_ring.py).
    """
    n_in = N_EMBD
    out = {}
    for label, types in (
        ("int8-row (kNativeI8Row 1001) x3", (K_NATIVE_I8_ROW,) * 3),
        ("Q4_K (12) x3", (12,) * 3),
        ("mixed: Q int8-row, K/V Q4_K", (K_NATIVE_I8_ROW, 12, 12)),
    ):
        d = triple_smem_bytes(n_in, types)
        out[label] = d
    return out


def pair_vs_triple_smem() -> dict:
    """The pair kernel's own request at the kA3b widths, for the comparison the dispatch asks for
    (reduction in temporary memory is NOT a fusion benefit; the pair kernel's request is the reference).
    """
    w = shape_widths("kA3b")   # n_embd 2048
    return {
        "pair_depth2_int8row_kib": round(smem_bytes(K_NATIVE_I8_ROW, K_NATIVE_I8_ROW, w["n_embd"], 2) / 1024, 1),
        "pair_depth3_int8row_kib": round(smem_bytes(K_NATIVE_I8_ROW, K_NATIVE_I8_ROW, w["n_embd"], 3) / 1024, 1),
        "pair_depth3_int8row_over_cap_by": max(0, smem_bytes(K_NATIVE_I8_ROW, K_NATIVE_I8_ROW, w["n_embd"], 3) - SMEM_CAP),
        "note": ("depth 3 at int8-row is already OVER the cap for kMoe/kA3b (pair_ring.py's own table, "
                 "README 'The honest finding on S4'). A TRIPLE at the same width is further over. The "
                 "fusion's temporary-memory story therefore gets WORSE, not better, at the production "
                 "format -- recorded here because the dispatch asked for temp-memory reduction to be "
                 "measured against occupancy cost, and at this width there is no temp-memory reduction "
                 "to have"),
    }


# ---------------------------------------------------------------- the verdict inputs, kept apart


def register_pressure_statement() -> str:
    """Qualitative, and labelled qualitative. The pair kernel's XR path holds x fragments in registers
    (n_in <= 3072, dense_tc.cu comment via the 0004 patch context); a triple kernel holds the SAME x but
    three output accumulators' worth of state across more tiles per block. The DB upgrade the pair kernel
    itself performs only when `occ == 1` (0004 patch context: `cudaOccupancyMaxActiveBlocksPerMultiprocessor`
    says one block per SM already) is direct evidence that the pair kernel is at one block per SM; a wider
    triple kernel cannot raise that, and its register count is a ptxas output, not a source claim.
    """
    return ("QUALITATIVE ONLY: the pair kernel already runs at one block per SM (the DB upgrade's own "
            "condition is occ == 1). A triple kernel's register and staging footprint is wider, so it "
            "cannot occupy more than the pair does, and its exact register count is a ptxas result. "
            "No register count is claimed here because none can be computed from source.")


def verdict() -> dict:
    """The analysis result. Every field is either arithmetic above or an explicit 'GPU quantity'."""
    adm = triple_admission()
    return {
        "class": "model-not-measurement",
        "question": "is the missing fused QSA Q/K/V projection (Strata #8684 item 2) worth implementing in Basalt?",
        "strata_item": ("Strata PR #8684 dense_i8_tc_q8_multi_mmvq: 2-3 Q8_0 INT8 TC projections sharing one "
                        "x_q8_1, T <= 8, n_in % 512 == 0, bitwise-parity tested against the separate calls. "
                        "Basalt's QSA does NOT have this shape (three dense_proj calls on three PDL streams), "
                        "so this is the one audit item that is a real gap -- and the only one analysed here."),
        "not_reimplemented": ("the other five safe-tier items (fused GDN QKV+Z, double-buffered INT8 TC GEMV, "
                              "PDL weight prefetch, shared-memory QSA block scoring, compact GDN scan) already "
                              "exist in Basalt per the six-item audit; none is proposed here"),
        "fusion_is_not_assumed_faster": True,
        "weight_traffic": weight_traffic_delta_bytes(),
        "launch_overhead": launches_removed_per_window(),
        "shared_memory": {"triple_admission_kA3b_n_in_2048": adm,
                          "pair_reference": pair_vs_triple_smem()},
        "register_pressure_and_occupancy": register_pressure_statement(),
        "temporary_memory": ("fusion does not reduce temporary memory at these widths: the fused kernel's "
                             "request is LARGER than the pair's (three tiles), and the triple at int8-row "
                             "n_in 2048 does not fit the 99 KiB cap the pair kernel uses at all "
                             "(over by {:,} B). A Q+K+V fusion would need a NEW kernel shape, not a reuse "
                             "of dense_tc_pair_kernel.".format(
                                 adm["int8-row (kNativeI8Row 1001) x3"]["over_cap_by_bytes"])),
        "conclusion": ("NOT QUANTIFIABLE AS A WIN ON THIS HOST, and the arithmetic does not favour it at the "
                       "production format: (1) fusion saves zero weight bytes -- the workload is "
                       "weight-bound and each matrix is read once either way; (2) the only removable traffic "
                       "is the bounded x_q8_1 re-read (<= ~4.2 KiB/layer/window at 18 rows), whose L2 "
                       "behaviour is a GPU quantity; (3) 20 launches per window are removed, but the three "
                       "calls already overlap under PDL, so the removable share of two launch gaps is "
                       "unknown and plausibly small inside a captured graph; (4) at the production int8-row "
                       "format a 3-slot triple kernel is OVER the 99 KiB shared-memory cap at n_in 2048, so "
                       "the fusion cannot reuse the pair kernel's shape and its occupancy cost is unknown "
                       "and, per the pair kernel's own occ == 1 evidence, cannot be better than the pair's. "
                       "RECOMMENDATION: do not write the kernel on the strength of this analysis. If a GPU "
                       "window is ever authorized, the cheap first experiment is NOT the kernel: it is an "
                       "nsys node trace of one solo decode window that counts the three QSA projection "
                       "launches' gaps and durations (the FOXFIRE_DISPATCH_PATH_AUDIT 'needs graph-node "
                       "trace' rows already name this as the open question), and only a measured launch-gap "
                       "sum above the noise would justify a kernel."),
        "blocked_pending_gpu_authorization": [
            "per-launch gap and duration of the three QSA dense_proj launches inside a captured graph "
            "(nsys --cuda-graph-trace=node on one short solo run; the dispatch audit names this exact gap)",
            "whether the 2nd/3rd launch's x_q8_1 reads hit L2 (the removable-traffic bound above is a bound, "
            "not a measurement)",
            "register count and occupancy of any triple-shaped kernel, and whether a 3-slot int8-row request "
            "at n_in 2048 could be granted at all (it exceeds the 99 KiB cap the pair kernel uses)",
            "bit-exactness of a fused triple against the three separate dense_proj calls (Strata's own test "
            "asserts 0-ULP parity for ITS kernel; a Basalt kernel would need the same proof against Basalt's "
            "three calls, which are different kernels on different streams)",
        ],
        "pair_ring_depth_candidate": ("S4 (0004-pair-tile-ring-depth.patch, --exp pair_ring=3) is UNRELATED and "
                                      "UNTOUCHED: the QSA path is not a pair call, so S4's kernel is not on "
                                      "the QSA projection path, and this analysis adds no flag, patch or gate. "
                                      "S4 stays an independent experiment with its own blocked list in "
                                      "results/starfire/manifests/starfire-patches.sha256.json."),
        "timing": None,
    }


if __name__ == "__main__":
    import json
    print(json.dumps(verdict(), indent=1))
