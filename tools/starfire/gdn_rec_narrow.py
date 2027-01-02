#!/usr/bin/env python3
"""STARFIRE S1 (#55370): narrow verify window for the GDN recurrent kernel. CPU model of the launch shape.

EVIDENCE CLASS: MODEL, NOT MEASUREMENT. This enumerates launch shapes and counts iterations. It carries no durations,
no speedup and no claim about SM contention. What a kernel actually costs on an RTX 5090 is BLOCKED pending GPU
authorization (results/starfire/manifests/starfire-patches.sha256.json, key `blocked_pending_gpu_authorization`, id S1).

The candidate and its provenance:
  Upstream sgl-project/sglang PR #55370, "[Perf] [NVIDIA] gdn: Use 8-column value tiles for SM120 target verify",
  merged 2026-12-06T16:34:52Z as `1aa4540dc6805eb907f904d16592c15707f98b76` (base `b69214f35e86050e9e7663fefb0836c2b630b323`,
  head `1674f86f2938441ff857021474d57aca6b8632cb`, 1 file: python/sglang/kernels/ops/attention/linear/
  fused_sigmoid_gating_recurrent.py). Recon: recon/starfire-s0.2/reviews/sgl-project__sglang-PR55370.json.
  What it does: `_select_recurrent_launch_config` returns `(BV, 1)` -- 8-column value tiles instead of 32 -- when
  `_is_sm120 and target_verify and not is_kda and n == 1 and k == 128 and v == 128`. Its own comment claims "BV=8 is
  24% faster than BV=32 and bit-identical; larger batches are unmeasured".

  Our local candidate (patches/starfire/basalt-sglang/0001-gdn-rec-narrow-verify-window.patch, `--exp
  gdn_rec_narrow`, default off) does NOT do that, and this module is the record of why. Upstream's BV is a Triton
  tile width over the value dimension. Basalt's value tile is fixed by its cluster layout: S = 128 columns of state
  per value head split over RG = 4 blocks (`rec_block`'s callers index by `blockIdx.x / 4` and `blockIdx.x % 4`),
  and a row's arithmetic is the staged rows, not the block width. What Basalt's `by_rows` selects is MAXT, the
  kernel's row count, and MAXT is also how many times `rec_block`'s per-token loops run. So the analogous knob here
  is the bucket width, not the tile width.

  The waste the local candidate removes: `rec_rows(maxt) = maxt <= 8 ? 8 : maxt` is the SHARED-MEMORY row count and
  is unchanged by the bucket, but the loop trip count is MAXT. A 3-token window in the `max_t <= 4` bucket runs 4
  iterations and one of them is dead; a 5-token window in `<= 8` runs 8 and three are dead. The engine's own
  `kDecMaxT` is 16 (include/basalt/kernels/gdn_window.hpp:20), so widths 1..16 are the whole domain.

What this file is:
  1. `bucket_of(max_t, narrow)`: the two bucketings, as the engine has them and as the flag would have them.
  2. `dead_tokens(...)`: how many of a window's staged rows carry no token, per window width.
  3. `shape_table(...)`: the whole 1..kDecMaxT domain under both bucketings, with the instantiation each needs, so
     the claim "no new instantiation" is checkable rather than asserted.
It is not a performance model. Nothing here can say whether narrowing is faster.
"""
from __future__ import annotations

# The domain the engine's GDN window kernel covers. include/basalt/kernels/gdn_window.hpp:20 `kDecMaxT = 16`.
KDEC_MAX_T = 16

# The bucket edges as the pristine engine has them: <=2 -> <2>, <=4 -> <4>, <=8 -> <8>, else <16>.
BASELINE_BUCKETS = ((2, 2), (4, 4), (8, 8))

# The flag-on bucketing: the window's own width, within the same set of instantiations.
NARROW_BUCKETS = ((2, 2), (3, 3), (4, 4), (8, 8))

# Every MAXT the file instantiates rec_block at, before or after. 16 is the else arm in both bucketings.
INSTANTIATED = (2, 3, 4, 8, 16)


def rec_rows(maxt: int) -> int:
    """The shared-memory row count, gdn_window.cu: `maxt <= 8 ? 8 : maxt`. Unchanged by the candidate."""
    return 8 if maxt <= 8 else maxt


def bucket_of(max_t: int, narrow: bool) -> int:
    """The kernel's MAXT for a window of `max_t` rows.

    With `narrow` False this is the pristine `by_rows`: the first edge whose bound is >= max_t, else 16.
    With `narrow` True the edges are the narrow set, so a window gets the smallest instantiation that fits it.
    Raises for max_t outside 1..KDEC_MAX_T: the engine never asks for a wider window, and a silent clamp here
    would let a test pass on a domain the engine does not have.
    """
    if not 1 <= max_t <= KDEC_MAX_T:
        raise ValueError(f"max_t {max_t} outside 1..{KDEC_MAX_T}: kDecMaxT is the engine's whole domain")
    buckets = NARROW_BUCKETS if narrow else BASELINE_BUCKETS
    for bound, width in buckets:
        if max_t <= bound:
            return width
    return 16


def dead_tokens(max_t: int, narrow: bool = False) -> int:
    """Staged rows that carry no token: MAXT - max_t. MAXT is the per-token loop trip count, so this is the
    iteration count the candidate removes."""
    return bucket_of(max_t, narrow) - max_t


def shape_table(max_t_max: int = KDEC_MAX_T) -> list[dict]:
    """Every window width in the domain under both bucketings."""
    rows = []
    for max_t in range(1, max_t_max + 1):
        b, n = bucket_of(max_t, False), bucket_of(max_t, True)
        rows.append({
            "max_t": max_t,
            "baseline_maxt": b,
            "narrow_maxt": n,
            "baseline_dead": b - max_t,
            "narrow_dead": n - max_t,
            "rec_rows": rec_rows(b),          # identical under both: the bucket does not move the shared-memory rows
            "rec_rows_narrow": rec_rows(n),
        })
    return rows


def new_instantiations() -> list[int]:
    """MAXT values the flag-on bucketing reaches that the pristine bucketing never did.

    [3] is the answer, and it is the honest one: the pristine bucketing's edges are 2, 4, 8, 16 and the narrow one
    adds 3, so K<3> is reached for the first time. That is NOT a new template -- rec_block is a template on MAXT and
    the file already instantiates it at 2, 4, 8 and 16 -- but it IS a new trip count, which means new code and new
    register/shared-memory pressure at MAXT = 3. The patch's comment says exactly that, and this function is what
    makes the "no new template" half of it a checked claim rather than an assertion.
    """
    base = {bucket_of(t, False) for t in range(1, KDEC_MAX_T + 1)}
    narrow = {bucket_of(t, True) for t in range(1, KDEC_MAX_T + 1)}
    return sorted(narrow - base)


def changed_widths() -> list[int]:
    """Window widths whose chosen MAXT differs between the two bucketings. Over the whole 1..kDecMaxT domain."""
    return [t for t in range(1, KDEC_MAX_T + 1) if bucket_of(t, False) != bucket_of(t, True)]


def report() -> dict:
    """The model's own output. No timings, by construction."""
    tbl = shape_table()
    changed = [r for r in tbl if r["baseline_maxt"] != r["narrow_maxt"]]
    return {
        "class": "model-not-measurement",
        "toggle": "--exp gdn_rec_narrow (default 0, off)",
        "patch": "patches/starfire/basalt-sglang/0001-gdn-rec-narrow-verify-window.patch",
        "upstream_pr": "#55370",
        "upstream_commit": "1aa4540dc6805eb907f904d16592c15707f98b76",
        "engine_base": "a8c99e072946458da9744423202cb2d3795cefa9",
        "kDecMaxT": KDEC_MAX_T,
        "domain": [r["max_t"] for r in tbl],
        "windows_whose_bucket_changes": [r["max_t"] for r in changed],
        "dead_tokens_removed_total": sum(r["baseline_dead"] - r["narrow_dead"] for r in tbl),
        "instantiations_before": sorted({r["baseline_maxt"] for r in tbl}),
        "instantiations_after": sorted({r["narrow_maxt"] for r in tbl}),
        "new_instantiations": new_instantiations(),
        "rec_rows_identical_under_both": all(r["rec_rows"] == r["rec_rows_narrow"] for r in tbl),
        "timing": None,
        "measured_scope": (
            "NOT MEASURED: no engine built or run for this candidate. Kernel durations for the narrow and the wide "
            "bucket, decode throughput at a sample size that can resolve a difference, and bit-exactness of the two "
            "bucketings are BLOCKED pending GPU authorization. Marlin-repacked NVFP4 weights and the local "
            "RadixArk checkpoint are both absent from this worktree."
        ),
        "upstream_claim_not_reproduced": (
            "PR #55370's own comment claims 24% over BV=32 on an RTX PRO 6000. That number is upstream's, on "
            "upstream's kernel and hardware, and nothing here reproduces or supports it."
        ),
    }


if __name__ == "__main__":
    import json
    import sys
    n = int(sys.argv[1]) if len(sys.argv) > 1 else KDEC_MAX_T
    print(json.dumps(shape_table(n), indent=1))
