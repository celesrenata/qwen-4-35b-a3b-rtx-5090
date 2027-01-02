"""STARFIRE B07: scratch-reuse accounting and the `layout_fits` overlap predicate (tools/starfire/scratch_accounting.py).

Evidence class: DERIVED, NOT MEASURED. Everything asserted here is arithmetic on sizes the repository already records
(docs/aftershock/AS04_MEMORY.md, docs/overclock/OC06_ELASTIC_VERIFIER.md, docs/phoenix/UPSTREAM_CORRECTNESS_AUDIT.md 4.2/4.3) or on a pure
predicate. No allocation is made, no engine is built, no timing is claimed.

Run:  pytest tests/starfire/test_starfire_b07_scratch.py -q     (no GPU, no numpy needed)
"""
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "starfire"))
import foxfire_env  # noqa: E402,F401
import scratch_accounting as sa  # noqa: E402


def test_the_module_is_accounting_only_and_says_so():
    # the candidate's whole scope is accounting: it must not be able to claim a measurement it did not take
    assert sa.MIB == 1024 * 1024
    assert set(sa.HC_READ_WRITES) == {"grs", "xn16"}
    assert set(sa.HC_READ_READS) == {"w", "slot_dev", "Dm", "shared", "sg"}
    assert len(sa.HC_READ_WRITES) == 2 and len(sa.HC_READ_READS) == 5   # 97c10413's two written spans, five read spans
    # the hc read writes T x 8192 B of BF16 image, four streams a token
    assert sa.HC_BF16_ROW_BYTES == 8192 and sa.HC_COUNT == 4


def test_xn16_is_t_times_8192():
    assert sa.xn16_bytes(0) == 0
    assert sa.xn16_bytes(1) == 8192
    # the two chunk sizes the repository records for a prompt read
    assert sa.xn16_bytes(15872) == 15872 * 8192 == 130_023_424
    assert sa.xn16_bytes(16385) == 16385 * 8192
    assert round(sa.xn16_bytes(15872) / sa.MIB, 1) == 124.0
    assert round(sa.xn16_bytes(2048) / sa.MIB, 1) == 16.0
    # linear in the row count: doubling the chunk doubles the image
    assert sa.xn16_bytes(2 * 4096) == 2 * sa.xn16_bytes(4096)
    with pytest.raises(ValueError):
        sa.xn16_bytes(-1)


def test_spans_overlap_is_the_half_open_interval_relation():
    # touching ends do not overlap: [0,10) and [10,20) are adjacent, the layout the fix produces
    assert not sa.spans_overlap((0, 10), (10, 10))
    assert not sa.spans_overlap((10, 10), (0, 10))
    assert sa.spans_overlap((0, 10), (5, 10))                    # partial
    assert sa.spans_overlap((5, 10), (0, 10))
    assert sa.spans_overlap((0, 100), (10, 10))                  # one inside the other
    assert not sa.spans_overlap((0, 10), (0, 100)) is False      # symmetric, and inside is still overlapping
    # an empty span overlaps nothing, whatever its offset
    assert not sa.spans_overlap((0, 0), (0, 100))
    assert not sa.spans_overlap((0, 100), (0, 0))
    assert not sa.spans_overlap((50, -4), (0, 100))              # a negative length is not a span
    # and the relation is symmetric
    for a, b in (((0, 10), (5, 10)), ((0, 10), (10, 10)), ((100, 8), (0, 4))):
        assert sa.spans_overlap(a, b) == sa.spans_overlap(b, a)


def test_layout_fits_accepts_a_disjoint_layout_and_rejects_the_bug_97c10413_fixed():
    # the read side, the five spans 97c10413 names, laid end to end with no gap
    reads = {"w": (0, 4096), "slot_dev": (4096, 8192), "Dm": (12288, 4096), "shared": (16384, 2048), "sg": (18432, 1024)}
    read_end = 18432 + 1024

    # a model-sized image: 8 rows, so the arithmetic below stays readable. The real image is T x 8192 B, asserted above.
    xn = sa.xn16_bytes(8)
    assert xn == 8 * 8192

    # the bug, in the shape 8d0062af produced and 97c10413 removed: grs written at the head of the buffer, xn16 written at the tail of the
    # read side, so the two written spans land on read spans the same call is still reading
    writes = {"grs": (0, 4096), "xn16": (read_end - xn, xn)}
    fits, violations = sa.layout_fits(writes, reads)
    assert not fits
    pairs = {(v["written"], v["read"]) for v in violations}
    # grs over w, and the tail-placed image over sg: it was placed to end at the read side's end, so it ends inside sg
    assert ("grs", "w") in pairs and ("xn16", "sg") in pairs
    # the image is wider than sg, so it also covers the read spans before it: a screen has to report every pair, not the first
    assert {"slot_dev", "Dm", "shared"} <= {v["read"] for v in violations if v["written"] == "xn16"}
    # each reported pair is a genuine intersection, recomputed independently of the predicate that produced it
    assert violations
    for v in violations:
        (wo, wl), (ro, rl) = writes[v["written"]], reads[v["read"]]
        assert v["shared_bytes"] == min(wo + wl, ro + rl) - max(wo, ro) > 0
    # one read span may be covered by several writers, so the bound holds per pair, not per accumulated read span:
    # a pair's shared bytes never exceed either side, and the per-writer total never exceeds that writer's own span
    per_write = {}
    for v in violations:
        (wo, wl), (ro, rl) = writes[v["written"]], reads[v["read"]]
        assert v["shared_bytes"] <= wl and v["shared_bytes"] <= rl
        per_write[v["written"]] = per_write.get(v["written"], 0) + v["shared_bytes"]
    for name, total in per_write.items():
        assert total <= writes[name][1]
    # every reported pair is distinct, so one writer covering one reader is reported once and only once
    assert len(violations) == len(pairs)
    # and the same layout with the written spans moved past the read side has nothing to report
    assert sa.layout_fits({"grs": (read_end, 4096), "xn16": (read_end + 4096, xn)}, reads)[0]

    # the fix: move the written spans past the read spans. The engine moved them; the check is what makes that verifiable.
    moved = {"grs": (read_end, 4096), "xn16": (read_end + 4096, xn)}
    fits2, violations2 = sa.layout_fits(moved, reads)
    assert fits2 and violations2 == []
    # a repaired layout stays repaired when the image is sized for a real 15,872-row chunk
    moved_real = {"grs": (read_end, 4096), "xn16": (read_end + 4096, sa.xn16_bytes(15872))}
    assert sa.layout_fits(moved_real, reads)[0]
    # placing that real image back at the read side's tail lands it over every read span, which is the bug the fix removes
    tail = read_end - sa.xn16_bytes(15872)
    assert not sa.layout_fits({"grs": (0, 4096), "xn16": (tail, sa.xn16_bytes(15872))}, reads)[0]

    # a written span that is merely adjacent to a read span is not a violation: the fix works because the spans touch, not by luck
    assert sa.layout_fits({"grs": (read_end, 4096)}, reads)[0]
    # ... and moving it one byte left of w's end is a violation of exactly one byte
    fits3, v3 = sa.layout_fits({"grs": (4095, 4096)}, {"w": (0, 4096)})
    assert not fits3 and v3 == [{"written": "grs", "read": "w", "shared_bytes": 1}]
    # two bytes left is two bytes shared: the count tracks the intrusion exactly
    assert sa.layout_fits({"grs": (4094, 4096)}, {"w": (0, 4096)})[1][0]["shared_bytes"] == 2
    # and clearing w entirely clears the violation
    assert sa.layout_fits({"grs": (4096, 4096)}, {"w": (0, 4096)})[0]
    # two written spans over the same read span report both, so one repair cannot hide another
    both = sa.layout_fits({"a": (0, 100), "b": (0, 100)}, {"r": (0, 100)})
    assert not both[0] and len(both[1]) == 2


def test_layout_fits_reports_every_overlap_not_just_the_first():
    # a screen has to see all of them, so one repair cannot hide another
    writes = {"grs": (0, 100), "xn16": (50, 100)}
    reads = {"a": (0, 100), "b": (80, 100)}
    fits, v = sa.layout_fits(writes, reads)
    assert not fits
    assert len(v) == 4                                            # grs/a, grs/b, xn16/a, xn16/b
    assert {(x["written"], x["read"]) for x in v} == {("grs", "a"), ("grs", "b"), ("xn16", "a"), ("xn16", "b")}
    assert all(x["shared_bytes"] > 0 for x in v)


def test_the_shared_byte_count_is_the_intersection_length():
    # [100,300) and [150,450) share [150,300): 150 bytes
    fits, v = sa.layout_fits({"w": (100, 200)}, {"r": (150, 300)})
    assert not fits and v == [{"written": "w", "read": "r", "shared_bytes": 150}]
    # containment reports the shorter span's length, not the longer one's
    assert sa.layout_fits({"w": (0, 1000)}, {"r": (10, 20)})[1][0]["shared_bytes"] == 20
    assert sa.layout_fits({"w": (10, 20)}, {"r": (0, 1000)})[1][0]["shared_bytes"] == 20
    # the count is symmetric in the two spans and independent of which side is named "write"
    a = sa.layout_fits({"w": (100, 200)}, {"r": (150, 300)})[1][0]["shared_bytes"]
    b = sa.layout_fits({"r": (100, 200)}, {"w": (150, 300)})[1][0]["shared_bytes"]
    assert a == b == 150


def test_the_recorded_sizes_are_the_ones_the_repository_records():
    a = sa.accounting({})
    assert a["class"] == "derived-not-measured"
    assert a["measured"] is None
    assert "NOT MEASURED" in a["measured_scope_placeholder"]
    # docs/aftershock/AS04_MEMORY.md: the prompt-read region at a 16,385-token warm prompt is 3.30 GiB
    assert a["prompt_read_region_mib"] == round(3.30 * 1024, 1) == 3379.2
    # the verifier arena at 48 rows
    assert a["verifier_arena_mib"] == 294.0
    # start's captured batch window graphs at 48 row counts
    assert a["spans"]["batch_window_graphs"]["mib"] == 244.0
    # reserve 700 MiB plus kGraphHeadroom 112 MiB, held for the whole run
    assert a["spans"]["reserve_plus_headroom"]["mib"] == 812.0
    assert a["spans"]["reserve_plus_headroom"]["role"] == "none"       # it is a floor, not a live span


def test_the_r1_bound_is_the_shorter_lifetime_and_is_not_a_saving():
    a = sa.accounting({})
    read = 3.30 * sa.GIB
    arena = 294.0 * sa.MIB
    assert sa.r1_reclaimable_bytes(read, arena) == arena             # the arena is the shorter of the two lifetimes
    assert sa.r1_reclaimable_bytes(arena, read) == arena             # symmetric: a bound is a bound
    assert sa.r1_reclaimable_bytes(0, arena) == 0
    assert a["r1_upper_bound_mib"] == round(arena / sa.MIB, 1) == 294.0
    # the bound is far below the region it would be shared with, so sharing could not have paid for itself even in principle
    assert a["r1_upper_bound_mib"] < a["prompt_read_region_mib"] / 10
    # and the verdict the repository reached is recorded, not re-argued here
    assert "rejected" in a["r1_verdict"] and "docs/aftershock/AS04_MEMORY.md" in a["r1_verdict"]


def test_the_arena_carries_state_across_rounds_so_sharing_cannot_be_lifetimes_compatible():
    # R1's second reason, asserted so a future edit cannot quietly turn the bound into a proposal
    arena = next(s for s in sa.SPANS if s[0] == "verifier_arena")
    region = next(s for s in sa.SPANS if s[0] == "prompt_read_region")
    assert arena[5].startswith("never") and "across rounds" in arena[5]
    assert region[5].startswith("QfnRead::finish")                    # the region is returned at finish, so a read is not the whole window
    # each arena member the repository names must appear in the recorded description
    for held in ("commit_", "hist_snap_", "tail_snap_"):
        assert held in arena[2]


def test_the_accounting_never_invents_a_measurement():
    a = sa.accounting({})
    # every span carries a lifetime it starts and ends in, and no span carries a number that only a run could produce
    for name, span in a["spans"].items():
        assert span["starts"] and span["ends"], name
        assert span["bytes"] > 0, name
    # the sum is the sum of the recorded spans, and nothing else is added to it
    assert a["sum_of_recorded_spans_mib"] == round(sum(s[1] for s in sa.SPANS) / sa.MIB, 1)
    # the candidate is a question about reuse, so it must not claim one
    assert "does not" in sa.__doc__
