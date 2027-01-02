#!/usr/bin/env python3
"""STARFIRE S2 (#55371): QSA verify staging depth, and the FP4-KV-pool applicability finding. CPU model of the shapes.

EVIDENCE CLASS: MODEL, NOT MEASUREMENT. This computes struct sizes and launch shapes from the constants in the
source. It carries no durations. Whether the larger dynamic shared-memory request is granted, and what the deeper
pipeline costs, are BLOCKED pending GPU authorization (results/starfire/manifests/starfire-patches.sha256.json, key
`blocked_pending_gpu_authorization`, ids S2).

The candidate and its provenance:
  Upstream sgl-project/sglang PR #55371, "[Perf] [NVIDIA] qsa: Attend straight from the KV pool for SM120 decode and
  verify", merged 2026-12-07T12:01:09Z as `87c7111d60cd96885c2df5a4f0b6f7ceefd45c95` (base
  `1aa4540dc6805eb907f904d16592c15707f98b76`, head `5c2a0527f6558747afee0a8fa209ea89d0a0ad0b`, 4 files). Recon:
  recon/starfire-s0.2/reviews/sgl-project__sglang-PR55371.json.
  What it does: adds `qsa_fp4_sparse_decode.py` (270 lines) and an `_sm120_fp4_sparse_decode()` gate so the SM120
  backend reads the selected KV -- FP4 or BF16 pool -- IN PLACE instead of gathering a copy first.

  FINDING, recorded rather than patched: Basalt already attends in place. `kv_mode_of` (qsa_dec_attn_body.inc:1116)
  returns 6 for NVFP4 and 5 for Q4_0 when `pools.k_q4`/`pools.v_q4` are set and `pools.kv_fp4` says which, and
  `qsa_dec_attn_supported` (line 1175) requires `pools.page_table != nullptr`. The FP4 rows are staged straight out
  of the pool through `cp_async` into the int8 rows (`KV_MODE == 5 || KV_MODE == 6` arms at lines 124, 194, 295,
  305, 345); there is no BF16 gather copy to remove. So #55371's change has no Basalt analogue, and the local
  candidate for this slot is a different change to the same kernel: the verify staging depth.

  Our local candidate (patches/starfire/basalt-sglang/0003-qsa-verify-deep-stage.patch, `--exp qsa_verify_deep_stage`,
  default off): the one-row verify shape stages VSTG_ONE = 4 tiles and the wide (two-row) shape stages VSTG_WIDE = 1
  (qsa_dec_attn_body.inc:1152-1153). With the flag set the wide shape stages four as well. `opt_in_merge<KIND>`
  (line 1135) returns early when `bytes <= 48 * 1024`, so the size of `VSmem<STG>` decides whether the dynamic
  shared-memory opt-in is even requested -- which is what this model computes.

What this file is:
  1. `vsmem_bytes(STG)`: the dynamic shared-memory request, from the struct at qsa_dec_attn_body.inc:751.
  2. `vcombine_bytes(RP, G)`: the two warps' partials the static_assert at line 814 requires to fit.
  3. `shape_ok(RP, NW, STG, G)`: the static_assert's three clauses, as a predicate.
  4. `launch_shape(n_rows)`: which arm the engine takes, and with what bytes and opt-in KIND.
It is not a performance model. Nothing here can say whether a deeper pipeline is faster.
"""
from __future__ import annotations

# qsa_dec_attn_body.inc:6-11 and :744-747, at engine base a8c99e072946458da9744423202cb2d3795cefa9.
HD = 256               # head_dim
VT = 32                # entries per tile
VSPAN = 128            # entries per span
VTPS = VSPAN // VT     # tiles per span
VROW = HD + 8          # fp16 tile row in halves (528 B: eight ldmatrix rows land in distinct banks)
KV_Q8_GROUP = 64       # include/basalt/models/qwen4exp/kernels/kv_q8.hpp:21
NSC = HD // KV_Q8_GROUP  # int8 scales per row = 4
VNW_ONE, VSTG_ONE = 8, 4
VRP_WIDE, VSTG_WIDE = 2, 1
VNW_WIDE = 2 * VRP_WIDE

# qsa_dec_attn_body.inc:1136 -- opt_in_merge returns early at or below this.
OPT_IN_FLOOR = 48 * 1024

# The shapes the engine is compiled for: include/basalt/models/qwen4exp/shape.hpp, heads per shape.
SHAPES = {"kFlash": 24, "kMoe": 16, "kA3b": 16}


def vsmem_bytes(stg: int) -> int:
    """sizeof(VSmem<stg>) as the struct at qsa_dec_attn_body.inc:751 lays it out.

    kc/vc are int8 [STG][VT][HD], ks/vs are uint16 [STG][VT][NSC], tile is __half [VT][VROW], row is int [VSPAN].
    Every member is alignas(16) and every member's size is a multiple of 16 here, so the sum is the size: no
    padding is added between members and none is needed after the last.
    """
    kc = stg * VT * HD           # int8, one byte each
    vc = stg * VT * HD
    ks = stg * VT * NSC * 2      # uint16, two bytes each
    vs = stg * VT * NSC * 2
    tile = VT * VROW * 2         # __half, two bytes each; ONE tile, shared by every stage
    row = VSPAN * 4              # int, the span's pool row for each entry, -1 masked
    return kc + vc + ks + vs + tile + row


def per_stage_bytes() -> int:
    """The part of the struct that grows with STG -- the increment each extra stage costs."""
    return 2 * VT * HD + 2 * VT * NSC * 2


def shared_tail_bytes() -> int:
    """The part that does NOT grow with STG: the one fp16 tile plus the span's row index."""
    return VT * VROW * 2 + VSPAN * 4


def vcombine_bytes(rp: int, g: int) -> int:
    """sizeof(VCombine<rp>): acc[RP][G][HD] floats plus m[RP][G] and l[RP][G] floats (line 805)."""
    return rp * g * HD * 4 + 2 * rp * g * 4


def shape_ok(rp: int, nw: int, stg: int, g: int) -> dict:
    """The static_assert at qsa_dec_attn_body.inc:814, clause by clause."""
    clauses = {
        "nw_ge_2rp": nw >= 2 * rp,
        "vcombine_fits_vsmem": vcombine_bytes(rp, g) <= vsmem_bytes(stg),
        "stg_le_4": stg <= 4,
    }
    return {"ok": all(clauses.values()), "clauses": clauses,
            "vcombine_bytes": vcombine_bytes(rp, g), "vsmem_bytes": vsmem_bytes(stg)}


def opt_in_requested(bytes_: int) -> bool:
    """Whether opt_in_merge<KIND> would call cudaFuncSetAttribute at all (line 1136's early return)."""
    return bytes_ > OPT_IN_FLOOR


def launch_shape(n_rows: int, deep_stage: bool, g: int = 8) -> dict:
    """The arm verify_attn_launch takes for `n_rows` rows, with the flag setting the candidate adds.

    KIND is the template argument of opt_in_merge: 4 + SEG for the one-row arm, 6 + SEG for both wide arms. SEG is
    not modelled here (it is the segmented-row template parameter, not a size), so KIND is reported as the base.
    """
    if n_rows == 1:
        rp, nw, stg = 1, VNW_ONE, VSTG_ONE
        kind = 4
        arm = "one-row"
    elif deep_stage:
        rp, nw, stg = VRP_WIDE, VNW_WIDE, VSTG_ONE     # the candidate's arm
        kind = 6
        arm = "wide-deep"
    else:
        rp, nw, stg = VRP_WIDE, VNW_WIDE, VSTG_WIDE
        kind = 6
        arm = "wide"
    b = vsmem_bytes(stg)
    return {
        "arm": arm,
        "rp": rp, "nw": nw, "stg": stg,
        "threads": 32 * nw,
        "vsmem_bytes": b,
        "vsmem_kib": b / 1024,
        "opt_in_kind_base": kind,
        "opt_in_requested": opt_in_requested(b),
        "static_assert": shape_ok(rp, nw, stg, g),
    }


def kv_mode_of(kv_fp4: bool, q4: bool) -> int:
    """kv_mode_of at qsa_dec_attn_body.inc:1116, reduced to the two facts that decide it: are the q4 pools set, and
    are they FP4. Alignment and the null checks are not modelled; -1 means 'not supported'."""
    if q4:
        return 6 if kv_fp4 else 5
    return 0


def report() -> dict:
    """The model's own output. No timings, by construction."""
    return {
        "class": "model-not-measurement",
        "toggle": "--exp qsa_verify_deep_stage (default 0, off)",
        "patch": "patches/starfire/basalt-sglang/0003-qsa-verify-deep-stage.patch",
        "upstream_pr": "#55371",
        "upstream_commit": "87c7111d60cd96885c2df5a4f0b6f7ceefd45c95",
        "engine_base": "a8c99e072946458da9744423202cb2d3795cefa9",
        "upstream_applicability": (
            "NOT APPLICABLE as upstream wrote it: Basalt already attends in place through the page table. "
            "kv_mode_of returns 6 (NVFP4) or 5 (Q4_0) when pools.k_q4/v_q4 are set and pools.kv_fp4 says which, and "
            "qsa_dec_attn_supported requires pools.page_table != nullptr. There is no BF16 gather copy to remove."
        ),
        "vsmsp": {f"VSmem<{s}>": vsmem_bytes(s) for s in (1, 4)},
        "vsmsp_kib": {s: round(vsmem_bytes(s) / 1024, 1) for s in (1, 4)},
        "opt_in_floor_bytes": OPT_IN_FLOOR,
        "opt_in_requested": {s: opt_in_requested(vsmem_bytes(s)) for s in (1, 4)},
        "one_row": launch_shape(1, False),
        "wide_default": launch_shape(2, False),
        "wide_with_flag": launch_shape(2, True),
        "static_assert_holds_for_every_shape": all(
            shape_ok(rp, nw, stg, SHAPES[name] // 2)["ok"]
            for name in SHAPES for rp, nw, stg in ((1, VNW_ONE, VSTG_ONE), (VRP_WIDE, VNW_WIDE, VSTG_WIDE),
                                                   (VRP_WIDE, VNW_WIDE, VSTG_ONE))
        ),
        "kv_mode": {"nvfp4": kv_mode_of(True, True), "q4_0": kv_mode_of(False, True), "bf16": kv_mode_of(False, False)},
        "timing": None,
        "measured_scope": (
            "NOT MEASURED: no engine built or run for this candidate. Whether the 83.0 KiB dynamic shared-memory "
            "request is granted on the target device, kernel time for the wide shape at staging depth 1 against 4, "
            "and bit-exactness of the two depths are BLOCKED pending GPU authorization. The local RadixArk "
            "checkpoint is absent from this worktree, so the QSA path cannot be exercised at all here."
        ),
        "unverified": (
            "The struct arithmetic above is computed from the source's own constants, not from a compiled sizeof: "
            "no host translation unit was built. opt_in_requested(True) for VSmem<4> says the opt-in WOULD be "
            "requested; whether cudaFuncSetAttribute then succeeds is a device property and is blocked."
        ),
    }


if __name__ == "__main__":
    import json
    print(json.dumps(report(), indent=1))
