#!/usr/bin/env python3
"""STARFIRE S3 (#55373): the NVFP4 low-M gate/up host bound. CPU model of the eligibility predicate.

EVIDENCE CLASS: MODEL, NOT MEASUREMENT. This evaluates a host-side predicate and counts blocks. It carries no
durations and no speedup claim. What the shape costs on an RTX 5090 is BLOCKED pending GPU authorization
(results/starfire/manifests/starfire-patches.sha256.json, key `blocked_pending_gpu_authorization`, id S3).

The candidate and its provenance:
  Upstream sgl-project/sglang PR #55373, "[Perf] [NVIDIA] moe: Fuse SM120 NVFP4 Marlin MoE for 2..8-token verify",
  merged 2026-12-08T11:02:40Z as `7e58c036172b09e68fabd20b91ba3fed0d5f4fa0` (base
  `a5587143ac9013a205c6d32f71685780e45ed3f8`, head `c89b7ef2da1eb21acf23871441589f800c70ea25`, 6 files). Recon:
  recon/starfire-s0.2/reviews/sgl-project__sglang-PR55373.json.
  What it does: adds `nvfp4_moe_lowm_sm120.cuh` (503 lines, mma.m16n8k16 bf16 on Marlin-repacked W4A16 experts,
  specialized to hidden 2048 / intermediate 512 / top-8, 1..8 tokens) and a Python gate
  `_use_nvfp4_moe_lowm_sm120` that takes it for `2 <= m <= min(8, sm120_qwen_request_rows())`; it also renames
  `_sm120_pdl_gemv_max_rows` to `_sm120_qwen_request_rows` in unquant.py so the two single-request kernels share one
  bound. The gate's row bound is INCLUSIVE OF 8 and the kernel is a new 503-line CUDA file.

  Our local candidate (patches/starfire/basalt-sglang/0002-gu-lowm40-nvfp4-rows2-one-token.patch, `--exp gu_lowm40`,
  default off) is NOT that. Basalt has no Marlin-repacked NVFP4 expert layout to read and no fused 1..8-token MoE
  kernel to add one to: its routed-expert gate/up is `native_gu_rows2_kernel` in src/kernels/cuda/iq_kernels.cu, and
  the only thing missing for a one-token verify window is the HOST bound. `gu_rows2` admits `cap_entries <= 16`
  (iq_kernels.cu:3803's `GU_CASE` macro); a one-token window's whole call is one entry per group, which already
  qualifies. What does not qualify is a call whose total entry count exceeds 16 while every group is still a single
  row -- a many-expert batch at one token. So the candidate adds `gu_lowm40_eligible(cap_entries)`: on, and the
  call's total is a single row.

  The device side is already shape-safe: `native_gu_rows2_kernel` branches on `(e1 - e0 == 1)` per group and falls
  back to its own `row_dot_multi<TG, 1, true, false, KC>` loop for a larger group (iq_kernels.cu:1815 onward). So a
  loosened host bound can only be slower, never wrong -- which is why this model checks the bound, not the bits.

What this file is:
  1. `gu_rows2_eligible(rows2_on, cap, bound)`: the pristine host rule.
  2. `lowm40_eligible(on, cap)`: the candidate's rule.
  3. `group_spread(cap_entries, n_groups)`: whether a call's entries can all be single-row groups.
  4. `blocks(...)`: the grid the two rules choose, so the block-count claim is arithmetic and not prose.
It is not a performance model and it does not model the kernel's arithmetic.
"""
from __future__ import annotations

# The pristine host bound for the rows2 shape, iq_kernels.cu's GU_CASE: `gu_rows2_on() && cap_entries <= 16`.
GU_ROWS2_BOUND = 16

# The candidate's bound. One entry per group means the call's total is one row.
GU_LOWM40_BOUND = 1

# The NVFP4 gate/up shape the branch is inside: `if constexpr (TG == 40)` and `L.n_embd == 2048`.
NVFP4_GGUF_TYPE = 40
NVFP4_N_EMBEDD = 2048

# Rows per block in the rows2 kernel: `constexpr int GU_ROWS = 8` (iq_kernels.cu:1704), one warp each.
GU_ROWS = 8


def gu_rows2_eligible(rows2_on: bool, cap_entries: int, bound: int = GU_ROWS2_BOUND) -> bool:
    """The pristine rule: the gate is on and the call's whole entry count is within `bound`."""
    return bool(rows2_on) and cap_entries <= bound


def lowm40_eligible(on: bool, cap_entries: int, bound: int = GU_LOWM40_BOUND) -> bool:
    """The candidate's rule: the gate is on and the call's whole entry count is a single row."""
    return bool(on) and cap_entries <= bound


def rows2_taken(rows2_on: bool, lowm40_on: bool, cap_entries: int) -> bool:
    """The patched branch condition, minus the `L.n_ff % 2 == 0` guard: `rows2 || gu_lowm40_eligible(cap)`."""
    return gu_rows2_eligible(rows2_on, cap_entries) or lowm40_eligible(lowm40_on, cap_entries)


def group_spread(cap_entries: int, n_groups: int) -> dict:
    """Can a call with `cap_entries` total entries have every group holding a single row?

    A group's range is [grp_start[g], grp_start[g + 1]), and the ranges partition the call's entries, so the sum of
    the group sizes is cap_entries. Every group is one row only when there is at most one entry in the whole call:
    with more entries than groups the pigeonhole principle forces some group to hold two or more.

    `ceiling_per_group` is the size the fullest group must have -- the ceiling of cap_entries / n_groups -- and it is
    reported whether or not every-group-one-row is possible, because that is the number that says how far a call is
    from the shape. `possible` is the predicate the candidate's bound turns on.
    """
    if n_groups <= 0:
        return {"possible": False, "reason": "no groups", "ceiling_per_group": None}
    ceiling = -(-cap_entries // n_groups)        # the fullest group must hold at least this many
    possible = cap_entries <= n_groups
    return {
        "possible": possible,
        "cap_entries": cap_entries,
        "n_groups": n_groups,
        "ceiling_per_group": ceiling,
        "reason": ("every group can hold one row" if possible
                   else f"{cap_entries} entries over {n_groups} groups forces a group of at least {ceiling}"),
    }


def blocks(cap_entries: int, n_ff: int, rows2: bool) -> int:
    """Grid x the launch uses.

    rows2: `(n_ff + GU_ROWS - 1) / GU_ROWS` blocks -- half the blocks, one warp per row pair.
    otherwise: one block per row, `2 * n_ff` (the multi kernel's `row = blockIdx.x * GU_ROWS + warp` over
    `2 * n_ff` rows, GU_ROWS rows a block).
    `n_ff` must be even for the rows2 shape at all; the branch guards on `L.n_ff % 2 == 0`.
    """
    if n_ff % 2:
        raise ValueError(f"n_ff {n_ff} is odd: the rows2 shape needs an even n_ff and the branch refuses it")
    if rows2:
        return (n_ff + GU_ROWS - 1) // GU_ROWS
    return 2 * n_ff


def report() -> dict:
    """The model's own output. No timings, by construction."""
    n_ff = 512        # Qwen4-35B-A3B's routed expert width, kMoe.ff / kA3b.ff in include/basalt/models/qwen4exp/shape.hpp
    return {
        "class": "model-not-measurement",
        "toggle": "--exp gu_lowm40 (default 0, off)",
        "patch": "patches/starfire/basalt-sglang/0002-gu-lowm40-nvfp4-rows2-one-token.patch",
        "upstream_pr": "#55373",
        "upstream_commit": "7e58c036172b09e68fabd20b91ba3fed0d5f4fa0",
        "engine_base": "a8c99e072946458da9744423202cb2d3795cefa9",
        "gguf_type": NVFP4_GGUF_TYPE,
        "n_embd": NVFP4_N_EMBEDD,
        "n_ff_modelled": n_ff,
        "gu_rows": GU_ROWS,
        "pristine_bound": GU_ROWS2_BOUND,
        "candidate_bound": GU_LOWM40_BOUND,
        "one_token_window": {
            "cap_entries": 1,
            "rows2_under_pristine_rule": gu_rows2_eligible(True, 1),
            "rows2_under_candidate_rule": rows2_taken(True, True, 1),
            "note": "a one-token window already qualified under the pristine bound of 16; the candidate adds nothing here",
        },
        "what_the_candidate_actually_adds": {
            "why": ("the pristine bound is on the call's TOTAL entry count (<= 16), and the candidate's is on the "
                    "same total but tighter (<= 1). So the candidate's arm admits a strict SUBSET of what the "
                    "pristine arm admits: it can only ever fire on a call the pristine rule already took. Its value "
                    "is not a new call being served -- it is that the shape is chosen for the one-token case by the "
                    "candidate's own explicit bound rather than by falling inside a bound written for 16-entry "
                    "windows, which is a latency argument, not a coverage one."),
            "example": {"cap_entries": 1, "n_groups": 1,
                        "spread": group_spread(1, 1),
                        "rows2_under_pristine_rule": gu_rows2_eligible(True, 1),
                        "rows2_under_candidate_rule": lowm40_eligible(True, 1)},
            "counterexample_that_is_NOT_added": {
                "cap_entries": 24, "n_groups": 24,
                "spread": group_spread(24, 24),
                "rows2_under_pristine_rule": gu_rows2_eligible(True, 24),
                "rows2_under_candidate_rule": lowm40_eligible(True, 24),
                "note": ("24 entries over 24 groups is every-group-one-row, so the SHAPE fits -- but the candidate's "
                         "bound is on the call's total, not per group, so it refuses this call and the pristine rule "
                         "refuses it too (24 > 16). Widening the bound to per-group coverage would be a different, "
                         "larger change and is NOT what this patch does."),
            },
            "honesty": ("this is the whole delta of the candidate, and it is smaller than its own comment implies. "
                        "The patch's comment leads with the one-token verify window; that window's cap_entries is "
                        "already inside the pristine bound of 16, so BOTH rules take the shape there and the "
                        "candidate changes no call's outcome. What it changes is which bound decides. Recorded as "
                        "such rather than presented as a coverage gain."),
        },
        "many_groups_one_token": {
            "cap_entries": 8,
            "n_groups": 8,
            "spread": group_spread(8, 8),
            "rows2_under_pristine_rule": gu_rows2_eligible(True, 8),
            "rows2_under_candidate_rule": rows2_taken(True, True, 8),
            "note": "also already inside the pristine bound of 16",
        },
        "blocks_rows2": blocks(1, n_ff, True),
        "blocks_multi": blocks(1, n_ff, False),
        "block_ratio": blocks(1, n_ff, False) / blocks(1, n_ff, True),
        "timing": None,
        "measured_scope": (
            "NOT MEASURED: no engine built or run for this candidate. Kernel time for the rows2 shape against the "
            "multi shape at one token, decode throughput, and bit-exactness of the two shapes are BLOCKED pending "
            "GPU authorization. Marlin-repacked NVFP4 weights are absent from this worktree, so the NVFP4 path "
            "cannot be exercised at all here."
        ),
        "upstream_not_carried": (
            "PR #55373's own kernel is a new 503-line CUDA file reading a Marlin-repacked W4A16 expert layout. Basalt "
            "has neither that layout nor a fused 1..8-token MoE kernel, so the kernel is NOT carried; what is carried "
            "is the host bound, and the row bound differs too (#55373 takes 2..8 rows, this takes exactly 1)."
        ),
    }


if __name__ == "__main__":
    import json
    print(json.dumps(report(), indent=1))
