#!/usr/bin/env python3
"""STARFIRE B07: scratch reuse accounting for the prompt-read region, CPU reference. Reads nothing, allocates nothing on a device.

EVIDENCE CLASS: DERIVED FROM SOURCE AND DOCUMENTED SIZES, NOT MEASURED. Every byte figure below is arithmetic on a size the repository already
records (docs/aftershock/AS04_MEMORY.md's table, docs/overclock/OC06_ELASTIC_VERIFIER.md, docs/phoenix/UPSTREAM_CORRECTNESS_AUDIT.md 4.3).
No run produced any of them. Nothing here may be cited as a measurement, and nothing here changes an allocation.

Why this exists (the candidate B07):
  Upstream `8d0062afc7883f036431dde53345302e82b637c0` moved the MoE combine's sum into the next hyper-connection read, and the read then wrote
  its scratch (`grs`, the row scales, and with BF16 hc matrices the normed rows' BF16 image `xn16`, T x 8192 B) over bytes it was still reading.
  `97c10413a41a014a9163adab86623cc8c01d2a07` (issue #1540) fixed it by moving the spans and adding a `layout_fits` check: the spans a read
  WRITES (`grs`, `xn16`) must not overlap the spans it READS (`w`, `slot_dev`, `Dm`, `shared`, `sg`). R0/R0D take the BF16 path
  (`o.hc_bf16 = !hc_fp8 && !holds("hc_attn_down.weight")`, and neither section is in those packs), so `xn16` exists on our packs.

  The reuse question is separate from the overlap bug and was left open in the repository: docs/overclock/OC06_ELASTIC_VERIFIER.md asks
  "Whether those temporary buffers can overlap the verifier's scratch was not tested", and docs/phoenix/TRANCHE3_DIRECTIVE.md asks for an
  allocation and lifetime inventory of the prompt workspace. docs/aftershock/AS04_MEMORY.md candidate R1 REJECTED sharing the prompt-read
  region with verification scratch, for two stated reasons: it does not help (the region is returned at `finish`) and the lifetimes are
  incompatible (the verifier arena carries `commit_`, `hist_snap_`, `tail_snap_` and lane 0's taps across rounds).

  This file is the accounting that question needs, and it is deliberately ONLY accounting:
    1. a span table (name, bytes, what it holds, who writes it, who reads it, when it starts, when it ends),
    2. the overlap predicate the engine's `layout_fits` implements, so a proposed layout can be checked before it is built,
    3. the R1 verdict recomputed from the recorded sizes, so the rejection is reproducible arithmetic rather than a sentence.
  It does not propose to share, does not resize, does not enable anything in the engine, and the numbers it prints are placeholders for a
  measurement, not measurements.

Sources for the sizes (all recorded in this repository; none measured here):
  prompt-read own region      3.30 GiB at a 16,385-token warm prompt, 3.02 GiB at a 15,872-token chunk, 1.92 GiB at 8,449, 0.37 GiB at 157
                              (docs/aftershock/AS04_MEMORY.md, `serve/qfn_read.cpp:402`, sized by `prefill/layout.cpp:551`)
  verifier arena              294.0 MiB at 48 rows (240.8 at 36, 107.6 at spec0's 6), sized at start, held for the whole run, carries state
  start's batch window graphs 244 MiB at 48 row counts
  reserve + headroom          700 + 112 MiB kept free for the whole run (`serve/kv.cpp:440`, `kGraphHeadroom`)
  hc read scratch xn16        T x 8192 B, T = chunk rows (`docs/phoenix/UPSTREAM_CORRECTNESS_AUDIT.md` 4.2/4.3)
"""
from __future__ import annotations

MIB = 1024 * 1024
GIB = 1024 * MIB

# --- the spans, as recorded. `writes`/`reads` are the hc-read span names of 97c10413 where they apply. ---
# name, bytes, what it holds, role, lifetime start, lifetime end
SPANS = (
    ("prompt_read_region", 3.30 * GIB, "the prompt workspace a read lends or owns", "write",
     "QfnRead::lend", "QfnRead::finish / round_begin"),
    ("verifier_arena", 294.0 * MIB, "commit_, hist_snap_, tail_snap_, lane 0's taps", "write",
     "verifier init", "never (holds state across rounds)"),
    ("batch_window_graphs", 244 * MIB, "the start's captured batch window graphs", "write",
     "warm_batch_graphs at start", "never (evict_batch_graph on OOM only)"),
    ("reserve_plus_headroom", (700 + 112) * MIB, "the free floor the cache may not enter", "none",
     "whole run", "whole run"),
)

# the hc read's own spans (97c10413's `layout_fits` operands), for the chunk-row arithmetic in xn16_bytes()
HC_READ_WRITES = ("grs", "xn16")
HC_READ_READS = ("w", "slot_dev", "Dm", "shared", "sg")
# The normed rows' BF16 image is recorded as `xn16`, T x 8192 B (docs/phoenix/UPSTREAM_CORRECTNESS_AUDIT.md 4.2/4.3), so 8192 B per chunk
# row, quoted from the source. tools/starfire/hc_rows.py carries the same figure for B10 and the two are asserted equal in
# tests/starfire/test_starfire_b10_hc_rows.py, so the two candidates cannot drift apart on it.
HC_BF16_ROW_BYTES = 8192
HC_COUNT = 4                      # streams per token


def xn16_bytes(chunk_rows: int) -> int:
    """Bytes of the normed rows' BF16 image for a chunk of `chunk_rows` prompt rows: T x 8192 B."""
    if chunk_rows < 0:
        raise ValueError("chunk rows must not be negative")
    return chunk_rows * HC_BF16_ROW_BYTES


def spans_overlap(a: tuple, b: tuple) -> bool:
    """True when two byte spans intersect. Spans are (offset, length) pairs; a zero-length span overlaps nothing."""
    (ao, al), (bo, bl) = a, b
    if al <= 0 or bl <= 0:
        return False
    return ao < bo + bl and bo < ao + al


def layout_fits(writes: dict, reads: dict) -> tuple[bool, list]:
    """The predicate `97c10413` added to `prefill/layout.cpp`, as a pure function over named (offset, length) spans.

    Returns (fits, violations). A violation names the written span, the read span it covers and the shared byte count. The engine's check is
    the same relation; this one is CPU-checkable and is what the tests exercise, so a candidate layout can be rejected before it is built.
    """
    violations = []
    for wname, wspan in writes.items():
        for rname, rspan in reads.items():
            if spans_overlap(wspan, rspan):
                lo = max(wspan[0], rspan[0])
                hi = min(wspan[0] + wspan[1], rspan[0] + rspan[1])
                violations.append({"written": wname, "read": rname, "shared_bytes": hi - lo})
    return (not violations), violations


def r1_reclaimable_bytes(read_bytes: float, arena_bytes: float) -> float:
    """What sharing the prompt-read region with the verifier arena could reclaim at best: the smaller of the two lifetimes.

    It is a bound, not a saving. docs/aftershock/AS04_MEMORY.md R1 rejects the sharing for two reasons that this function does not model:
    the region is already returned at `finish` (so the reclaim is zero outside a read) and the arena carries state across rounds (so the
    overlap is not safe at any size). Both reasons are asserted by the tests in tests/starfire/ so a future change cannot quietly turn this
    bound into a claim.
    """
    return min(read_bytes, arena_bytes)


def accounting(rows: dict) -> dict:
    """The report the candidate would print under its own toggle. Pure arithmetic over the recorded sizes."""
    total = sum(s[1] for s in SPANS)
    read = dict((s[0], s[1]) for s in SPANS)
    return {
        "class": "derived-not-measured",
        "spans": {s[0]: {"bytes": int(s[1]), "mib": round(s[1] / MIB, 1), "holds": s[2], "role": s[3],
                         "starts": s[4], "ends": s[5]} for s in SPANS},
        "sum_of_recorded_spans_mib": round(total / MIB, 1),
        "prompt_read_region_mib": round(read["prompt_read_region"] / MIB, 1),
        "verifier_arena_mib": round(read["verifier_arena"] / MIB, 1),
        "r1_upper_bound_mib": round(r1_reclaimable_bytes(read["prompt_read_region"], read["verifier_arena"]) / MIB, 1),
        "r1_verdict": "rejected by docs/aftershock/AS04_MEMORY.md R1; this file recomputes the bound only, it does not re-open the decision",
        "measured": None,
        "measured_scope_placeholder": "NOT MEASURED: no engine was built or run for this candidate. Pending GPU authorization.",
    }


if __name__ == "__main__":
    import json
    a = accounting({})
    print(json.dumps(a, indent=1))
    print(f"xn16 at a 15,872-token chunk (T = 15,872): {xn16_bytes(15872) / MIB:.1f} MiB")
    print(f"xn16 at a 2,048-token chunk:               {xn16_bytes(2048) / MIB:.1f} MiB")
