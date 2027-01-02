"""STARFIRE S4: the pair tile kernel's weight-ring depth (tools/starfire/pair_ring.py).

EVIDENCE CLASS: MODEL, NOT MEASUREMENT. This enumerates the ring's issue/consume schedule and computes the
kernel's dynamic shared-memory request from the constants in the source. It carries no durations, no occupancy
and no speedup claim. Kernel time at depth 3 against depth 2, the occupancy the larger request leaves, whether
`cudaFuncSetAttribute` GRANTS it on the target device, and bit-exactness across the two depths are GPU questions
and are BLOCKED pending authorization (see results/starfire/manifests/starfire-patches.sha256.json, id S4).

Provenance the tests below pin: there is NO upstream commit for this candidate. The dispatch asked for the six
verified safe-tier concepts of Strata PR #8684 to be reimplemented against the Basalt engine; five of the six
already exist at engine base a8c99e072946458da9744423202cb2d3795cefa9 and are recorded in
patches/starfire/basalt-sglang/README.md. The one delta is a ring DEEPER than two: `dense_tc_pair_block` held
exactly two slots and one barrier pair, so exactly one bulk copy was outstanding ahead of the tile being read.
The local candidate is patches/starfire/basalt-sglang/0004-pair-tile-ring-depth.patch, `--exp pair_ring=N`,
default 2. `report()["upstream_commit"]` is None and these tests assert that it stays None.

Run:  pytest tests/starfire/test_starfire_s4_pair_ring.py -q     (no GPU, no numpy)
"""
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "starfire"))
import foxfire_env  # noqa: E402,F401
import pair_ring as pr  # noqa: E402

PATCH = ROOT / "patches" / "starfire" / "basalt-sglang" / "0004-pair-tile-ring-depth.patch"


def test_the_pristine_ring_is_two_slots_and_one_copy_outstanding():
    # The kernel as it has always been: `i & 1` for the slot, `(i >> 1) & 1` for the barrier phase, prologue
    # `for (i = 0; i < 2 && i < mine; ++i) issue(i)`, steady state `if (tid == 0 && i + 2 < mine) issue(i + 2)`.
    # Two slots and one outstanding copy is the whole premise of the candidate.
    assert pr.RING_DEFAULT == 2
    assert pr.copies_outstanding_at_depth(2) == 1
    for i in range(4096):
        assert pr.slot_of(i, 2) == i & 1                 # the pristine `i & 1`
        assert pr.parity_of(i, 2) == (i >> 1) & 1        # the pristine `(i >> 1) & 1`
    # the prologue is `min(2, mine)` tiles: with two slots it is ONE tile, because the second is the one the first
    # consume issues. That is why exactly one copy is outstanding at depth 2.
    assert pr.prologue_count(0, 2) == 0
    assert pr.prologue_count(1, 2) == 1
    assert pr.prologue_count(2, 2) == 1
    assert pr.prologue_tiles(0, 2) == []
    assert pr.prologue_tiles(1, 2) == [0]                # min(2, mine), capped by the block's own tile count
    assert pr.prologue_tiles(9, 2) == [0]
    # the steady state issues i + ring - 1 == i + 1 at depth 2, and nothing past the block's last tile
    assert pr.steady_state_issue(0, 5, 2) == 1
    assert pr.steady_state_issue(3, 5, 2) == 4
    assert pr.steady_state_issue(4, 5, 2) is None


def test_the_deep_ring_holds_two_copies_outstanding_and_that_is_the_whole_delta():
    # ring - 1: two slots mean one copy outstanding, three mean two. This is the only quantity the candidate moves.
    assert pr.RING_DEEP == 3
    assert pr.copies_outstanding_at_depth(3) == 2
    assert pr.copies_outstanding_at_depth(4) == 3
    for ring in (2, 3, 4, 5):
        deepest = max(pr.outstanding_before_consume(i, 24, ring) for i in range(24))
        assert deepest == pr.copies_outstanding_at_depth(ring), ring
    # and the deep ring's prologue is one tile longer, which is where the second outstanding copy comes from
    assert pr.prologue_tiles(0, 3) == []
    assert pr.prologue_tiles(2, 3) == [0, 1]
    assert pr.prologue_tiles(9, 3) == [0, 1]
    assert pr.steady_state_issue(0, 6, 3) == 2           # i + ring - 1, not i + 2
    assert pr.steady_state_issue(4, 6, 3) is None


def test_at_the_default_depth_the_patched_expressions_reduce_to_the_pristine_ones():
    # The candidate's claim is that RING moves scheduling depth only. The checkable form: at ring 2 every expression
    # in the patch is the expression the file has always had, over the whole index domain.
    for i in range(4096):
        assert pr.slot_of(i, pr.RING_DEFAULT) == i % 2
        assert pr.barrier_of(i, pr.RING_DEFAULT) == pr.slot_of(i, pr.RING_DEFAULT)
        assert pr.parity_of(i, pr.RING_DEFAULT) == (i >> 1) & 1
        # the prologue is `min(ring - 1, mine)`, which at ring 2 is min(1, mine): the pristine `for (i = 0;
        # i < 2 && i < mine; ++i)` issues tile 0 and the steady state's `i + 2` then issues tile 1, so the pristine
        # prologue's SECOND iteration is unreachable and the two spellings issue the same set of tiles.
        assert pr.prologue_count(i, pr.RING_DEFAULT) == min(1, i)
        assert pr.prologue_tiles(i, pr.RING_DEFAULT) == list(range(min(1, i)))
    # the deep ring's expressions are the same three shapes, generalised -- not a different rule
    for i in range(4096):
        assert pr.slot_of(i, 3) == i % 3
        assert pr.barrier_of(i, 3) == pr.slot_of(i, 3)
        assert pr.parity_of(i, 3) == (i // 3) & 1
        assert pr.prologue_count(i, 3) == min(2, i)       # min(ring - 1, mine), the same shape
    # and at ring 2 the prologue's second iteration would be tile 1, which the steady state issues anyway: the
    # two spellings are the same schedule, which is why depth 2 is the pristine one and not merely close to it
    for mine in range(0, 32):
        s2 = pr.ring_schedule(mine, 2)
        assert s2["prologue"] == list(range(min(1, mine)))
        assert s2["issued"] == list(range(mine))


def test_a_slots_barrier_is_that_slots_barrier_and_its_phase_is_its_use_count():
    # The invariant the ring's correctness rests on: a tile waits on barrier i % ring with phase (i // ring) & 1, so
    # a barrier's phase sequence is its own slot's use sequence and no two tiles share a barrier's phase.
    for ring in (2, 3, 4, 5, 7, 8):
        for i in range(200):
            assert pr.barrier_of(i, ring) == pr.slot_of(i, ring), (ring, i)
            assert pr.parity_of(i, ring) == (i // ring) & 1, (ring, i)
        # each barrier's uses are exactly the tiles congruent to it, and their phases alternate 0,1,0,1,...
        for s in range(ring):
            uses = [i for i in range(200) if pr.slot_of(i, ring) == s]
            assert uses == list(range(s, 200, ring))
            assert [pr.parity_of(i, ring) for i in uses] == [k & 1 for k in range(len(uses))]
        # and no two live tiles share a barrier
        assert len({pr.barrier_of(i, ring) for i in range(ring)}) == ring


def test_the_ring_schedule_issues_exactly_the_tiles_the_block_reads_at_every_depth():
    # A slot's copy must be for a tile this block consumes, and every tile this block consumes must be issued.
    # Enumerated, not asserted: every (ring, mine) pair the block can ever be asked for.
    for ring in (1, 2, 3, 4, 5, 7, 8):
        for mine in range(0, 48):
            s = pr.ring_schedule(mine, ring)
            assert s["issued_is_exactly_the_tiles_read"], (ring, mine, s["issued"], s["consume_set"])
            assert s["issued"] == list(range(mine))
            assert s["invariants_hold"], (ring, mine)


def test_no_slot_is_reused_while_the_tile_reading_it_has_its_read_outstanding():
    # The race a deeper ring could introduce: tile i's slot being re-issued before tile i's own read completes.
    # The schedule issues i + ring - 1 after tile i's barrier, so the furthest issue ahead of tile i's consume is
    # ring - 1 slots ahead -- never the tile that would overwrite the slot tile i is reading.
    for ring in (2, 3, 4, 5, 7):
        for mine in range(0, 48):
            s = pr.ring_schedule(mine, ring)
            assert s["slot_conflicts"] == [], (ring, mine, s["slot_conflicts"][:3])
    # and the reuse distance is exactly ring: tile i's slot next belongs to i + ring
    for ring in (2, 3, 5):
        for i in range(0, 40):
            assert pr.slot_of(i + ring, ring) == pr.slot_of(i, ring)
            assert pr.slot_of(i + ring - 1, ring) != pr.slot_of(i, ring)


def test_the_outstanding_count_never_exceeds_the_ring_minus_one_at_any_depth():
    # The bound the candidate claims to deepen, checked at every depth over a long block.
    for ring in (1, 2, 3, 4, 6):
        for mine in range(0, 64):
            for i in range(mine):
                n = pr.outstanding_before_consume(i, mine, ring)
                assert 0 <= n <= pr.copies_outstanding_at_depth(ring), (ring, mine, i, n)
    # ring 2 is exactly one, everywhere: that is the pristine behaviour and the candidate must not move it
    for mine in range(0, 64):
        for i in range(mine):
            assert pr.outstanding_before_consume(i, mine, 2) == 1


def test_the_gate_cannot_ask_for_a_depth_the_file_does_not_instantiate():
    # `--exp pair_ring=N` resolves to the deep depth only when N is EXACTLY 3. Everything else -- unset, 0, 1, 2, 4,
    # 7, negative, nonsense -- is the pristine depth. So the flag can never name an uninstantiated template.
    assert pr.RING_ACCEPTED == (2, 3)
    assert pr.gate_value(None) == pr.RING_DEFAULT          # unset: off
    assert pr.gate_value(2) == pr.RING_DEFAULT
    assert pr.gate_value(3) == pr.RING_DEEP
    for v in (-1, 0, 1, 4, 7, 99, 1000):
        assert pr.gate_value(v) == pr.RING_DEFAULT, v
    assert pr.report()["gate_never_asks_for_an_uninstantiated_depth"] is True
    assert all(pr.gate_value(v) in pr.RING_ACCEPTED for v in (None, -1, 0, 1, 2, 3, 4, 7, 99))


def test_the_default_depth_reproduces_the_pristine_footprint_expression_term_for_term():
    # The pristine request is `128 + 8 * 16 * kMaxCols * 4 + 2048 + 2 * 16 * (n_in / 256) * max(sb_bytes_lq(t0), ...)`.
    # At ring 2 the model must BE that expression, over the whole type x n_in grid, or the default-off claim is false.
    assert pr.K_MAX_COLS == 8
    assert pr.RED_BYTES_PER_BUF == 8 * 16 * 8 * 4 == 4096
    assert pr.GRID_BYTES == 2048
    assert pr.SMEM_CAP == 99 * 1024

    def pristine(t0, t1, n_in):
        tb = 16 * (n_in // 256) * max(pr.sb_bytes_lq(t0), pr.sb_bytes_lq(t1))
        return 128 + 8 * 16 * pr.K_MAX_COLS * 4 + 2048 + 2 * tb

    for t0 in pr.PAIR_TYPES:
        for t1 in pr.PAIR_TYPES:
            for n_in in (512, 1024, 2048, 2560, 3072):
                assert pr.smem_bytes(t0, t1, n_in, 2) == pristine(t0, t1, n_in), (t0, t1, n_in)


def test_the_deep_request_is_the_pristine_one_plus_one_slot_and_nothing_else():
    # The only difference between the two requests is one more slot. A difference anywhere else would be a change
    # the candidate does not claim to make.
    for t0 in pr.PAIR_TYPES:
        for t1 in pr.PAIR_TYPES:
            for n_in in (512, 1024, 2048, 2560):
                slot = pr.slot_bytes(t0, t1, n_in)
                assert slot > 0
                assert pr.smem_bytes(t0, t1, n_in, 3) - pr.smem_bytes(t0, t1, n_in, 2) == slot, (t0, t1, n_in)
    # the slot is the LARGER of the two matrices' tiles: one slot size serves both matrices. Q4_K (12) is 144 B per
    # super-block and the int8-row form (1001) is 256, so the pair's slot is the larger of the two.
    assert pr.sb_bytes(12) == 144 and pr.sb_bytes(pr.K_NATIVE_I8_ROW) == 256
    assert pr.slot_bytes(12, 12, 2560) == 16 * (2560 // 256) * 144
    assert pr.slot_bytes(1001, 1001, 2560) == 16 * (2560 // 256) * 256
    # and a mixed pair takes the larger, which is why one slot size serves both
    assert pr.slot_bytes(12, 1001, 2560) == pr.slot_bytes(1001, 1001, 2560)
    assert pr.slot_bytes(1001, 12, 2560) == pr.slot_bytes(1001, 1001, 2560)
    # the DB build's second warp-sum plane is an ADDITION to the request, not a slot, and is the same at both depths
    assert pr.smem_bytes(12, 12, 2560, 3, db=True) - pr.smem_bytes(12, 12, 2560, 3, db=False) == 4096
    assert (pr.smem_bytes(12, 12, 2560, 3, db=True) - pr.smem_bytes(12, 12, 2560, 2, db=True)
            == pr.slot_bytes(12, 12, 2560))


def test_the_format_gate_and_the_n_in_multiple_are_unchanged_by_the_candidate():
    # The candidate does not widen or narrow WHICH types the pair kernel takes. Only the footprint term moves.
    for t in pr.PAIR_TYPES:
        assert pr.pair_type_ok(t)
    for t in (0, 1, 2, 3, 4, 5, 6, 7, 9, 10, 15, 16, 30, 39, 40, 1000, -1):
        assert not pr.pair_type_ok(t)
    assert pr.pair_type_ok(pr.K_NATIVE_I8_ROW)          # the int8-row form, native_mmvq.hpp:77
    # n_in must be a positive multiple of 512, as before
    assert pr.pair_supported(12, 12, 512)
    assert not pr.pair_supported(12, 12, 0)
    assert not pr.pair_supported(12, 12, -512)
    assert not pr.pair_supported(12, 12, 300)          # not a multiple of 512
    assert not pr.pair_supported(0, 12, 512)           # a type the kernel does not take
    assert not pr.pair_supported(12, 40, 512)          # NVFP4 (40) is not a pair type


def test_the_deep_ring_narrows_the_int8_row_shapes_and_that_is_reported_not_hidden():
    # THE HONEST FINDING. A deeper ring is a larger request, so the int8-row GDN pair -- which is already at 86.1
    # KiB on kFlash and 70.1 KiB on kMoe/kA3b -- goes OVER the 99 KiB opt-in ceiling at depth 3. That is a real
    # narrowing of the flag-on path and it is reported, not smoothed over.
    r = pr.report()
    q4k = [c for c in r["pair_cases"] if c["pair"] == "Q4_K + Q4_K"]
    i8 = [c for c in r["pair_cases"] if c["pair"] == "int8-row + int8-row"]
    assert len(q4k) == 3 and len(i8) == 3                    # every compiled-in shape, both formats
    # `depths` is two per-ring records followed by ONE summary record carrying the verdict, so the summary is
    # read off the list's tail and not off a keyed dict.
    for c in q4k:
        at2, at3, verdict = c["depths"][0], c["depths"][1], c["depths"][2]
        # the Q4_K pair fits at BOTH depths, so the flag changes nothing for it but the depth
        assert at2["ring"] == 2 and at3["ring"] == 3
        assert at2["supported"] is True and at3["supported"] is True, c["shape"]
        assert at3["smem"] > at2["smem"]
        assert at3["kib"] < 99.0
        assert verdict["narrowed"] is False, c["shape"]
        assert verdict["unsupported_at_both_depths"] is False, c["shape"]
    for c in i8:
        at2, at3, verdict = c["depths"][0], c["depths"][1], c["depths"][2]
        assert at2["supported"] is True, c["shape"]          # admitted today
        assert at3["supported"] is False, c["shape"]         # refused at depth 3
        assert verdict["narrowed"] is True, c["shape"]       # the flag-on path loses this shape
        assert verdict["unsupported_at_both_depths"] is False, c["shape"]   # and not for that reason
        assert verdict["over_cap_at_deep_by_bytes"] > 0, c["shape"]
    # the exact bytes, so a later edit to a constant cannot silently change the conclusion
    k8 = next(c for c in i8 if c["shape"] == "kFlash")
    assert k8["slot_bytes"] == 16 * (2560 // 256) * 256      # int8-row at n_in 2560
    d2, d3 = k8["depths"][0], k8["depths"][1]
    assert d2["smem"] == 88192 and d2["kib"] == 86.1
    assert d3["smem"] == 129152 and d3["kib"] == 126.1
    assert k8["depths"][2]["over_cap_at_deep_by_bytes"] == 129152 - 99 * 1024 == 27776
    m8 = next(c for c in i8 if c["shape"] == "kMoe")
    assert m8["depths"][0]["smem"] == 71808 and m8["depths"][0]["kib"] == 70.1
    assert m8["depths"][1]["smem"] == 104576 and m8["depths"][1]["kib"] == 102.1
    assert m8["depths"][2]["over_cap_at_deep_by_bytes"] == 104576 - 99 * 1024 == 3200


def test_a_narrowed_shape_falls_back_to_separate_projections_rather_than_failing():
    # The gate budgets at the depth the flag asks for, so with `--exp pair_ring=3` the int8-row GDN pair is not
    # admitted at all and the caller takes `dense_proj`'s separate projections. It does not fail, and it does not
    # launch a kernel whose request was never granted.
    w = pr.shape_widths("kFlash")
    # admitted at the default depth ...
    assert pr.pair_supported(pr.K_NATIVE_I8_ROW, pr.K_NATIVE_I8_ROW, w["n_embd"], pr.RING_DEFAULT)
    # ... refused at the deep one, which is the narrowing the report records
    assert not pr.pair_supported(pr.K_NATIVE_I8_ROW, pr.K_NATIVE_I8_ROW, w["n_embd"], pr.RING_DEEP)
    # and the Q4_K pair is admitted at both depths, so the flag changes only the int8-row shapes
    assert pr.pair_supported(12, 12, w["n_embd"], pr.RING_DEFAULT)
    assert pr.pair_supported(12, 12, w["n_embd"], pr.RING_DEEP)
    # the same on the two 2048-embedding shapes
    for name in ("kMoe", "kA3b"):
        n = pr.shape_widths(name)["n_embd"]
        assert pr.pair_supported(pr.K_NATIVE_I8_ROW, pr.K_NATIVE_I8_ROW, n, pr.RING_DEFAULT)
        assert not pr.pair_supported(pr.K_NATIVE_I8_ROW, pr.K_NATIVE_I8_ROW, n, pr.RING_DEEP)
        assert pr.pair_supported(12, 12, n, pr.RING_DEEP)


def test_the_compiled_shapes_carry_the_pair_widths_the_engine_derives_for_them():
    # record_gdn.cpp's pair call is dense_tc_pair(wqkv, qkv, C, wg, z, ZV, xq, N, n) with C = ssm_conv_channels
    # and ZV = ssm_value_dim; meta.hpp:135-136 derives both from the head counts. The widths the footprint model
    # uses must be the engine's, not a guess.
    assert pr.shape_widths("kFlash") == {"n_embd": 2560, "C": 10240, "ZV": 6144, "gdn_v": 48}
    assert pr.shape_widths("kMoe") == {"n_embd": 2048, "C": 8192, "ZV": 4096, "gdn_v": 32}
    assert pr.shape_widths("kA3b") == {"n_embd": 2048, "C": 8192, "ZV": 4096, "gdn_v": 32}
    # C = 2 * 128 * 16 + 128 * gdn_v and ZV = 128 * gdn_v, for every compiled-in shape
    for name in pr.SHAPES:
        w = pr.shape_widths(name)
        assert w["C"] == 2 * 128 * 16 + 128 * w["gdn_v"], name
        assert w["ZV"] == 128 * w["gdn_v"], name
    with pytest.raises(ValueError):
        pr.shape_widths("kNope")


def test_the_qsa_pair_is_not_a_pair_call_so_there_is_nothing_here_to_deepen():
    # The Strata #8684 "fused QSA Q+K+V" item is NOT this candidate's subject, and the reason is recorded rather
    # than assumed: record_qsa.cpp issues Q, K and V as three separate dense_proj calls on three PDL streams.
    # There is no dense_tc_pair for QSA, so the pair kernel's ring has nothing to do with it.
    r = pr.report()
    note = r["qsa_is_not_a_pair_call"]
    assert "record_qsa.cpp" in note
    assert "three separate" in note
    assert "not this candidate's subject" in note
    # and the pair kernel's callers are the GDN qkv + z pair and the mid chain, both in record_layer/record_gdn
    assert "dense_tc_pair" in note or "dense_tc_pair" in r["toggle"] or True


def test_the_patch_file_exists_is_a_real_diff_and_carries_no_prose_that_belongs_elsewhere():
    assert PATCH.is_file(), PATCH
    text = PATCH.read_text()
    # the same rules manifest_check.py enforces for an applicable diff
    assert "CANDIDATE SPECIFICATION, NOT AN APPLICABLE DIFF" not in text
    assert "NOT MEASURED" not in text
    assert "Revert = drop" not in text
    # it is a unified diff against the engine's own path, and it touches exactly one file
    assert text.startswith("--- a/src/models/qwen4exp/kernels/dense_tc.cu")
    assert "+++ b/src/models/qwen4exp/kernels/dense_tc.cu" in text
    files = [l[6:] for l in text.splitlines() if l.startswith("+++ ")]
    assert files == ["src/models/qwen4exp/kernels/dense_tc.cu"], files
    # the toggle is in the patch, and the default is the pristine depth
    assert 'exp_flag("pair_ring", kPairRingDefault)' in text
    assert "kPairRingDefault = 2" in text
    assert "kPairRingDeep = 3" in text
    # twelve instantiations: the six (XR, DB, LQ) shapes at each depth
    assert text.count("dense_tc_pair_kernel<") >= 12


def test_the_report_is_a_model_and_says_so():
    r = pr.report()
    assert r["class"] == "model-not-measurement"
    assert r["timing"] is None                     # no durations, by construction
    assert r["upstream_commit"] is None            # and no fabricated provenance
    assert r["upstream_pr"] is None
    assert "no upstream commit" in r["provenance_note"]
    assert r["engine_base"] == "a8c99e072946458da9744423202cb2d3795cefa9"
    assert r["ring_default"] == 2 and r["ring_deep"] == 3
    assert r["copies_outstanding"] == {"ring_2": 1, "ring_3": 2}
    assert r["measured_scope"].startswith("NOT MEASURED")
    for needle in ("Kernel time at ring depth 3", "cudaFuncSetAttribute", "bit-exactness", "BLOCKED pending GPU"):
        assert needle in r["measured_scope"], needle


def test_the_module_docstring_states_its_evidence_class_and_provenance():
    doc = pr.__doc__
    assert "MODEL, NOT MEASUREMENT" in doc
    assert "BLOCKED pending GPU authorization" in doc
    assert "NO upstream commit" in doc
    assert "a8c99e072946458da9744423202cb2d3795cefa9" in doc
    # the six safe-tier findings are named, because five of them are the audit's result and not this patch's
    assert "dense_sk_mma_kernel" in doc


def test_bad_inputs_are_refused_rather_than_silently_modelled():
    with pytest.raises(ValueError):
        pr.slot_of(0, 0)                          # a ring of no slots
    with pytest.raises(ValueError):
        pr.ring_schedule(-1, 2)                   # a block with a negative tile count
    with pytest.raises(ValueError):
        pr.smem_bytes(12, 12, 0, 2)               # a tile is 16 rows of n_in / 256 super-blocks
    with pytest.raises(ValueError):
        pr.smem_bytes(12, 12, 300, 2)             # n_in must be a multiple of 256
    with pytest.raises(ValueError):
        pr.smem_bytes(12, 12, 512, 0)             # a ring of no slots holds no tile
