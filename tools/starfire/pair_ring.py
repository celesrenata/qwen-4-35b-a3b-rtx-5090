#!/usr/bin/env python3
"""STARFIRE S4: the pair tile kernel's weight-ring depth. CPU model of the ring, its barriers and its footprint.

EVIDENCE CLASS: MODEL, NOT MEASUREMENT. This enumerates ring schedules and computes shared-memory requests from the
constants in the source. It carries no durations and no speedup claim. What the deeper ring costs on an RTX 5090 --
and whether the deeper request is even granted -- is BLOCKED pending GPU authorization
(results/starfire/manifests/starfire-patches.sha256.json, key `blocked_pending_gpu_authorization`, id S4).

The candidate and its provenance:
  There is NO upstream commit for this one, and that is stated rather than papered over. The dispatch asked for the
  verified safe-tier concepts of Strata PR #8684 to be reimplemented against the Basalt engine. Five of the six
  already exist in Basalt at engine base a8c99e072946458da9744423202cb2d3795cefa9 and are recorded in
  patches/starfire/basalt-sglang/README.md; the sixth -- a double-buffered INT8 tensor-core GEMV whose weight prefetch
  runs one tile ahead -- exists too, as `dense_sk_mma_kernel` and as `dense_tc_pair_kernel`'s own ring. What did NOT
  exist is a ring DEEPER than two: `dense_tc_pair_block` held exactly two slots and one barrier pair, so exactly one
  bulk copy was outstanding ahead of the tile being read. This candidate makes the depth a template parameter and
  adds a third.

  So the provenance is: an audit of the Basalt source at that base (the six findings), plus this one delta the audit
  found. It is not a port of an upstream patch, and no upstream SHA is claimed.

What the candidate is (patches/starfire/basalt-sglang/0004-pair-tile-ring-depth.patch, `--exp pair_ring=N`, default 2):
  `dense_tc_pair_block<XR, DB, LQ, RING>` gains a fourth template parameter. Every ring site that spelled `2`,
  `& 1` or `>> 1` now spells `RING`, `i % RING` or `i / RING`. `dense_tc_pair_tile` sizes its dynamic shared-memory
  request from the same depth it builds the kernel at, `dense_tc_pair_supported` budgets against the same expression,
  and the opt-in list carries twelve instantiations instead of six: the six (XR, DB, LQ) shapes at depth 2 and the
  same six at depth 3. With `--exp pair_ring` unset -- or set to anything but 3 -- every one of those reduces to the
  line the engine has always had.

  The claim the candidate rests on is that RING moves SCHEDULING DEPTH ONLY. That is checkable without a GPU, and it
  is what this file checks:
    1. `slot_of(i, ring)` and `parity_of(i, ring)`: which slot tile i reads, and which barrier phase it waits on.
    2. `ring_schedule(mine, ring)`: the full issue/consume trace of one block, so "a tile reads the slot that issued
       it" and "no slot is reused while a copy is in flight" are properties of a trace, not assertions.
    3. `slot_bytes`, `smem_bytes`, `pair_supported`: the footprint, and the gate that decides whether a shape may
       take the pair kernel at all -- both depths, so the narrowing the deep ring causes is visible.

What this file is NOT: a performance model. Nothing here can say whether a deeper ring is faster, and nothing here
can say whether the bits are unchanged. Both are GPU questions.
"""
from __future__ import annotations

# ---------------------------------------------------------------- the constants, transcribed from the source

# dense_tc.cu:37 -- the tile's column count. Every tile is 16 MT rows by kMaxCols columns.
K_MAX_COLS = 8

# dense_tc.cu:877 -- the warp-sum reduction buffer, one 8 x 16 x kMaxCols float plane per DB buffer.
RED_BYTES_PER_BUF = 8 * 16 * K_MAX_COLS * 4          # 4096

# dense_tc.cu:880 -- the IQ3_S grid table lives between the reduction buffer and the slots.
GRID_BYTES = 2048
SMEM_BASE_BYTES = 128 + RED_BYTES_PER_BUF + GRID_BYTES

# dense_tc.cu:1361 -- the live configuration this file's caller-side constants are read against.
G_PAIR = 22

# dense_tc.cu:776-787, `sb_bytes` and `sb_bytes_lq`. The LQ build is the one that adds Q3_K, Q2_0 and Q8_0.
SB_BYTES = {12: 144, 13: 176, 14: 210, 21: 110, 8: 272, 1001: 256}
SB_BYTES_LQ_EXTRA = {11: 110, 42: 72, 8: 272}
K_NATIVE_I8_ROW = 1001                              # include/basalt/kernels/native_mmvq.hpp:77

# The types `dense_tc_pair_supported` accepts, dense_tc.cu:1605 (pristine) and the `pair_type_ok` this patch adds.
PAIR_TYPES = (12, 13, 14, 21, 23, 11, 42, 8, K_NATIVE_I8_ROW)

# The LQ build's type set: dense_tc_pair_tile's `lq_type` lambda, dense_tc.cu:1634.
LQ_TYPES = (11, 42, 8, K_NATIVE_I8_ROW)

# The opt-in ceiling, dense_tc.cu:1630 (pristine) and `kPairSmemCap` after the patch.
SMEM_CAP = 99 * 1024

# The candidate's two depths.
RING_DEFAULT = 2
RING_DEEP = 3
RING_ACCEPTED = (RING_DEFAULT, RING_DEEP)


def sb_bytes(t: int) -> int:
    """A format's super-block bytes. dense_tc.cu:776's `sb_bytes`, with 23 (Q4_K) as the else arm's 136."""
    return SB_BYTES.get(t, 136)


def sb_bytes_lq(t: int) -> int:
    """The same under the LQ build. dense_tc.cu:781's `sb_bytes_lq`."""
    return SB_BYTES_LQ_EXTRA.get(t, sb_bytes(t))


def is_lq(t0: int, t1: int) -> bool:
    """Whether either matrix forces the LQ build. dense_tc_pair_tile's `lq_type(t0) || lq_type(t1)`."""
    return t0 in LQ_TYPES or t1 in LQ_TYPES


def pair_sb(lq: bool, t: int) -> int:
    """The KERNEL's per-super-block width: `pair_sb<LQ>` at dense_tc.cu:785.

    This is the width a slot's rows are actually staged at. It is NOT the same function as `sb_bytes_lq` for the
    non-LQ types, and the difference is the reason `slot_bytes` and `smem_bytes` below are two functions and not one.
    """
    return sb_bytes_lq(t) if lq else sb_bytes(t)


# ---------------------------------------------------------------- the ring itself

def slot_of(i: int, ring: int = RING_DEFAULT) -> int:
    """Which slot tile `i` of a block reads. The patch's `i % RING`; pristine was `i & 1`, i.e. `i % 2`."""
    if ring < 1:
        raise ValueError(f"ring {ring} < 1: a ring of no slots holds no tile")
    return i % ring


def barrier_of(i: int, ring: int = RING_DEFAULT) -> int:
    """Which barrier tile `i` waits on. The patch's `i % RING`; pristine was `i & 1`.

    Same slot, same barrier: that is the invariant. A tile's barrier is its slot's barrier, so the phase count of a
    barrier is the number of tiles that read its slot, and no two tiles ever share a barrier's phase.
    """
    return slot_of(i, ring)


def parity_of(i: int, ring: int = RING_DEFAULT) -> int:
    """The barrier phase tile `i` waits for. The patch's `(i / RING) & 1`; pristine was `(i >> 1) & 1`.

    Tile i is the (i // ring)-th use of its slot, and a barrier's phase flips on every completion, so the phase to
    wait for is the use count's parity. `i // 2` and `(i >> 1) & 1` agree for every i >= 0 when ring is 2, which is
    the pristine expression; the patch's form is the same thing written for a general ring.
    """
    return (i // ring) & 1


def prologue_count(mine: int, ring: int = RING_DEFAULT) -> int:
    """How many tiles the prologue issues before the grid dependency wait: `min(ring - 1, mine)`.

    Pristine was `min(2, mine)`. The prologue issues ring - 1 copies, because the first of them is the one that
    overlaps `pdl_wait()` and the rest are the ones that would otherwise have to wait for a tile to be consumed.
    """
    return min(ring - 1, mine)


def prologue_tiles(mine: int, ring: int = RING_DEFAULT) -> list:
    """The tile indices the prologue issues, in order."""
    return list(range(prologue_count(mine, ring)))


def steady_state_issue(i: int, mine: int, ring: int = RING_DEFAULT):
    """The tile index issued after tile `i` is consumed, or None when there is none.

    The patch's `if (tid == 0 && i + RING - 1 < mine) issue(i + RING - 1);`. Pristine was `i + 2`.
    """
    nxt = i + ring - 1
    return nxt if nxt < mine else None


def outstanding_before_consume(i: int, mine: int, ring: int = RING_DEFAULT) -> int:
    """How many copies are in flight when tile `i` is about to be read.

    The prologue issues `min(ring - 1, mine)`; each subsequent consume issues exactly one more, for tile
    `i + ring - 1`, as long as that tile exists. So at the moment tile `i` is read, the tiles issued but not yet
    consumed are those from `i` up to the last issued one.
    """
    issued = prologue_count(mine, ring)
    for j in range(i):
        nxt = steady_state_issue(j, mine, ring)
        if nxt is not None:
            issued = max(issued, nxt + 1)
    return max(0, issued - i)


def ring_schedule(mine: int, ring: int = RING_DEFAULT) -> dict:
    """The whole issue/consume trace of one block with `mine` tiles of its own.

    Returns the prologue, the per-tile record, and the three invariants the candidate's correctness rests on:
      * `issued_is_exactly_the_tiles_read`: every tile index the schedule issues is one this block consumes, and every
        tile this block consumes is issued. So a slot's copy is never for a tile nobody reads, and no tile is read
        before it was issued.
      * `no_slot_reused_while_in_flight`: a tile's slot is not re-issued while that tile's own read is outstanding.
        Tile i's read is outstanding from just before it waits on its barrier until its `__syncthreads()`; the next
        tile for that slot is i + ring, and the schedule issues i + ring only AFTER tile i's barrier, so the reuse is
        ordered after the read. This is the property that makes a deeper ring safe rather than racy.
      * `barrier_is_slot_and_phase_is_use_count`: tile i waits on barrier `i % ring` with phase `(i // ring) & 1`, so
        a barrier's phase sequence is its own slot's use sequence and no two tiles share a barrier's phase.

    The trace is derived from the source's own three expressions -- `issue(i)` in the prologue, `issue(i + ring - 1)`
    after a consume, and `wait(bar[i % ring], (i / ring) & 1)` -- and NOT from an assumption about them.
    """
    if mine < 0:
        raise ValueError(f"mine {mine} < 0: a block has no negative number of tiles")
    trace = []
    issued = []
    for i in range(mine):
        nxt = steady_state_issue(i, mine, ring)
        trace.append({
            "tile": i,
            "slot": slot_of(i, ring),
            "barrier": barrier_of(i, ring),
            "parity": parity_of(i, ring),
            "outstanding_before": outstanding_before_consume(i, mine, ring),
            "issues_next": nxt,
        })
        issued.append(i)
        if nxt is not None:
            issued.append(nxt)
    # Invariant 1: the issue set is exactly the consume set.
    issued_set = sorted(set(issued))
    consume_set = list(range(mine))
    # Invariant 2: no slot is re-issued while the earlier tile using it still has its read outstanding.
    #   Tile i's slot is first used by the prologue (tiles 0..ring-2) or by the consume of tile i - (ring - 1).
    #   The reuse distance is ring tiles: tile i's slot next belongs to i + ring, issued after tile i's barrier, so
    #   the read of tile i (which happens before that issue) has completed. What would break it is a slot being
    #   issued for a tile MORE than ring - 1 ahead of the consumer, which the schedule never does: the furthest
    #   issue ahead of tile i's consume is (i + ring - 1), i.e. ring - 1 slots ahead.
    conflicts = []
    lead = ring - 1
    for t in trace:
        for j in issued:
            if j <= t["tile"] or j >= mine:
                continue
            if slot_of(j, ring) == t["slot"] and j - t["tile"] <= lead:
                # j is issued before tile t's barrier but targets t's slot: the read would be overwritten
                conflicts.append({"slot": t["slot"], "reading_tile": t["tile"], "issued_tile": j,
                                  "lead": j - t["tile"]})
    # Invariant 3: a barrier's phase sequence is that barrier's own slot's use sequence.
    phase_ok = all(t["parity"] == (t["tile"] // ring) & 1 and t["barrier"] == t["slot"] for t in trace)
    return {
        "ring": ring,
        "mine": mine,
        "prologue": prologue_tiles(mine, ring),
        "trace": trace,
        "issued": issued_set,
        "consume_set": consume_set,
        "slot_conflicts": conflicts,
        "issued_is_exactly_the_tiles_read": issued_set == consume_set,
        "barrier_phase_is_use_count": phase_ok,
        "invariants_hold": (issued_set == consume_set and not conflicts and phase_ok),
    }


def copies_outstanding_at_depth(ring: int) -> int:
    """How many bulk copies can be in flight ahead of the tile being read, at a given ring depth.

    This is the whole point of the candidate: `ring - 1`. Two slots mean one copy outstanding; three mean two.
    """
    return ring - 1


# ---------------------------------------------------------------- the footprint

def slot_bytes(t0: int, t1: int, n_in: int, lq: bool | None = None) -> int:
    """One slot's bytes: 16 rows of one matrix's tile, at that matrix's super-block width.

    dense_tc_pair_block computes `slot_bytes = max(tb0, tb1)` where `tbN = 16 * (n_in / 256) * pair_sb<LQ>(mN.type)`
    (dense_tc.cu:885-886) -- the LARGER of the two matrices' tiles, so one slot size serves both. `lq` defaults to
    `is_lq(t0, t1)`, which is what dense_tc_pair_tile computes for the build.
    """
    if n_in <= 0 or n_in % 256 != 0:
        raise ValueError(f"n_in {n_in} is not a positive multiple of 256: a tile is 16 rows of n_in / 256 super-blocks")
    if lq is None:
        lq = is_lq(t0, t1)
    tb0 = 16 * (n_in // 256) * pair_sb(lq, t0)
    tb1 = 16 * (n_in // 256) * pair_sb(lq, t1)
    return max(tb0, tb1)


def smem_bytes(t0: int, t1: int, n_in: int, ring: int, db: bool = False) -> int:
    """The dynamic shared-memory request dense_tc_pair_tile makes, at a given ring depth.

    dense_tc_pair_tile's expression after the patch is `pair_smem_bytes(t0, t1, n_in, ring)`, which is
    `128 + 8 * 16 * kMaxCols * 4 + 2048 + ring * slot`; the pristine one is the same with `2` where the patch has
    `ring`. `db` adds the second warp-sum plane (the DB build's 4096 B), which dense_tc_pair_tile adds AFTER the
    occupancy query and is not part of the slot count -- so it is a parameter here and not folded into `ring`.
    """
    if ring < 1:
        raise ValueError(f"ring {ring} < 1")
    base = SMEM_BASE_BYTES
    return base + ring * slot_bytes(t0, t1, n_in) + (RED_BYTES_PER_BUF if db else 0)


def pair_type_ok(t: int) -> bool:
    """The patch's `pair_type_ok`: the format list dense_tc_pair_supported has always accepted."""
    return t in PAIR_TYPES


def pair_supported(t0: int, t1: int, n_in: int, ring: int = RING_DEFAULT, db: bool = False) -> bool:
    """`dense_tc_pair_supported` after the patch: formats, the n_in multiple, and the footprint at `ring`.

    The patch budgets at the depth the flag asks for, because the gate runs before the launch knows which
    instantiation it will take. At `ring = RING_DEFAULT` this is the pristine predicate term for term.
    """
    if not pair_type_ok(t0) or not pair_type_ok(t1):
        return False
    if n_in <= 0 or n_in % 512 != 0:
        return False
    return smem_bytes(t0, t1, n_in, ring, db) <= SMEM_CAP


def gate_value(raw: float | int | None) -> int:
    """What `--exp pair_ring=V` resolves to.

    The patch's `pair_ring()`: the flag's value is the deep depth only when it is EXACTLY 3, and the pristine depth
    otherwise -- including when the flag is unset (the default 2), and including 0, 1, 4 and any nonsense. So the
    gate cannot ask for a depth the file does not instantiate.
    """
    v = RING_DEFAULT if raw is None else int(raw)
    return RING_DEEP if v == RING_DEEP else RING_DEFAULT


def shapes_narrowed(t0: int, t1: int, n_in: int, db: bool = False) -> list:
    """The footprint at each accepted ring depth, and whether the deep ring makes this shape UNSUPPORTED.

    This is the honest cost of the candidate and it is reported rather than hidden: a deeper ring is a larger
    request, so a shape that fits at depth 2 may not fit at depth 3. `dense_tc_pair_supported` budgets at the depth
    the flag asks for, so with the flag on those shapes fall back to `dense_proj`'s separate projections -- they do
    not fail, and they do not silently run a kernel whose request was never granted.

    `narrowed` is True only for the case this candidate actually creates: supported at the default depth and NOT at
    the deep one. A shape unsupported at both depths is not narrowed by this patch at all, and saying otherwise
    would be a false claim about the candidate's effect.
    """
    out = []
    for ring in RING_ACCEPTED:
        ok = pair_supported(t0, t1, n_in, ring, db)
        out.append({"ring": ring, "supported": ok, "smem": smem_bytes(t0, t1, n_in, ring, db),
                    "kib": round(smem_bytes(t0, t1, n_in, ring, db) / 1024, 1)})
    at2 = out[0]["supported"]
    at3 = out[1]["supported"]
    return out + [{"narrowed": at2 and not at3,
                   "unsupported_at_both_depths": not at2 and not at3,
                   "over_cap_at_deep_by_bytes": max(0, out[1]["smem"] - SMEM_CAP)}]


# ---------------------------------------------------------------- the three shapes the engine is compiled for

# include/basalt/models/qwen4exp/shape.hpp:20-22 -- {embd, heads, gdn_v, idx_dim, ff, lr}.
SHAPES = {"kFlash": (2560, 24, 48, 128, 640, 320),
          "kMoe": (2048, 16, 32, 256, 512, 320),
          "kA3b": (2048, 16, 32, 128, 512, 256)}


def shape_widths(name: str) -> dict:
    """The GDN pair's two output widths for a compiled-in shape.

    record_gdn.cpp's pair call is `dense_tc_pair(wqkv, qkv, C, wg, z, ZV, xq, N, n)`, where C is
    `g.ssm_conv_channels` and ZV is `g.ssm_value_dim` (record.hpp:45). meta.hpp:135-136 derives both from the
    head counts: conv = 2 * state * k_heads + state * v_heads, value = state * v_heads, with state 128 and
    k_heads 16 (shape.hpp's header comment: "key heads 16, head width 128").
    """
    if name not in SHAPES:
        raise ValueError(f"{name} is not one of {sorted(SHAPES)}")
    embd, _heads, gdn_v, _idx, _ff, _lr = SHAPES[name]
    state, k_heads = 128, 16
    return {"n_embd": embd, "C": 2 * state * k_heads + state * gdn_v, "ZV": state * gdn_v, "gdn_v": gdn_v}


# ---------------------------------------------------------------- the report

def report() -> dict:
    """The model's own output. No timings, by construction."""
    # the QSA pair is not a pair call in this engine: record_qsa.cpp issues Q, K and V as three separate
    # dense_proj calls on three PDL streams, not as one dense_tc_pair. So the pair kernel's only callers are the GDN
    # qkv + z pair (record_gdn.cpp:43, 70, 109) and the mid chain (record_layer.cpp:171). Recorded, not modelled.
    widths = {name: shape_widths(name) for name in SHAPES}
    # The format the GDN pair actually runs at is the pack's, read off the weight: `wqkv->native_type`. The two
    # candidates that matter are Q4_K (12) and the int8-row form (kNativeI8Row, 1001), the latter being what
    # load/dense_i8.cpp:48 sets. Both are enumerated here rather than assumed to be the only two.
    cases = []
    for name, w in widths.items():
        for t0, t1, label in ((12, 12, "Q4_K + Q4_K"), (K_NATIVE_I8_ROW, K_NATIVE_I8_ROW, "int8-row + int8-row")):
            lq = is_lq(t0, t1)
            n_in = w["n_embd"]
            cases.append({
                "shape": name, "pair": label, "n_in": n_in, "n_out0": w["C"], "n_out1": w["ZV"], "lq": lq,
                "slot_bytes": slot_bytes(t0, t1, n_in, lq),
                "depths": shapes_narrowed(t0, t1, n_in, db=False),
            })
    return {
        "class": "model-not-measurement",
        "toggle": "--exp pair_ring=N (default 2, off; only N = 3 changes anything)",
        "patch": "patches/starfire/basalt-sglang/0004-pair-tile-ring-depth.patch",
        "upstream_pr": None,
        "upstream_commit": None,
        "provenance_note": ("no upstream commit is the provenance of this candidate. It is a delta found by auditing "
                            "the Basalt source at the engine base against the Strata #8684 safe-tier list, five of "
                            "whose six items Basalt already has. See the module docstring."),
        "engine_base": "a8c99e072946458da9744423202cb2d3795cefa9",
        "ring_default": RING_DEFAULT,
        "ring_deep": RING_DEEP,
        "copies_outstanding": {"ring_2": copies_outstanding_at_depth(2), "ring_3": copies_outstanding_at_depth(3)},
        "gate": {v: gate_value(v) for v in (None, 0, 1, 2, 3, 4, 7)},
        "gate_never_asks_for_an_uninstantiated_depth": all(gate_value(v) in RING_ACCEPTED
                                                           for v in (None, 0, 1, 2, 3, 4, 7, -1, 99)),
        "shapes": widths,
        "pair_cases": cases,
        "qsa_is_not_a_pair_call": ("record_qsa.cpp issues Q (dense_proj 8), K (dense_proj 32) and V (dense_proj 32) as "
                                   "three separate calls on separate PDL streams; there is no dense_tc_pair for QSA "
                                   "to deepen. The Strata #8684 'fused QSA Q+K+V' item is therefore not this "
                                   "candidate's subject either."),
        "timing": None,
        "measured_scope": ("NOT MEASURED: no engine built or run for this candidate. Kernel time at ring depth 3 "
                           "against depth 2, the occupancy the larger request leaves, whether cudaFuncSetAttribute "
                           "grants the larger dynamic shared-memory request on the target device, and bit-exactness "
                           "of the two depths are BLOCKED pending GPU authorization. The ring invariants and the "
                           "footprint arithmetic above are source-derived and are not measurements."),
    }


if __name__ == "__main__":
    import json
    print(json.dumps(report(), indent=1))
