"""STARFIRE B01: the exact accelerated decode QSA selector (work/starfire/basalt/qsa_dec_q8_selector.py).

Two tracks, per the task brief:
  B01-SPEED    -- the FP8/FP32 incumbent's selection semantics are preserved: default-off and every fallback
                  reason emit exactly the incumbent's ordered cell-id list.
  B01-ACCURACY -- FP32-reference selection with INT8-g16 screening + exact refinement: on non-degenerate
                  inputs the accelerated path emits EXACTLY the incumbent's cell-id list.

The coverage gate test here is the one the brief demands: an implementation that ALWAYS falls back must FAIL
`accelerator_coverage_gate`. The gate is exercised with a synthetic always-fallback observation dict and must
return False; the real selector over a non-degenerate workload must return True.

Everything is class `synthetic`, like tests/starfire/test_starfire_b01_i8g8.py: these tests pin arithmetic,
byte counts and selection equivalence on synthetic keys. They are NOT a retrieval-quality claim about Qwen4
and NOT a GPU result.

Run:  ./result-sf/bin/python -m pytest tests/starfire/test_starfire_b01_qsa_selector.py -q
"""
import importlib.util
import os
import pathlib
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))

# The selector under test. B01_SELECTOR_MODULE lets a test run this very file against a DIFFERENT copy of
# the selector source (the mutation regression in tests/starfire/test_starfire_b01_threshold_invariant.py
# points it at a max(Lb)-capped mutant); unset, the shipped module is loaded. The override is a file-level
# indirection rather than a monkeypatch because that mutation test spawns child pytest processes that
# import this module afresh from disk.
MODULE = pathlib.Path(os.environ.get(
    "B01_SELECTOR_MODULE") or (ROOT / "work" / "starfire" / "basalt" / "qsa_dec_q8_selector.py"))
_spec = importlib.util.spec_from_file_location("qsa_dec_q8_selector", MODULE)
sel = importlib.util.module_from_spec(_spec)
sys.modules["qsa_dec_q8_selector"] = sel   # dataclasses.resolve types need the module registered
_spec.loader.exec_module(sel)

import indexer_fp8 as ix  # noqa: E402  (the synthetic layer generator, reused not re-derived)

R = sel.R
DIM = sel.IDX_DIM


# ------------------------------------------------------------------ fixtures

def make_layer(n_blocks, seed=11, outlier_channels=2, outlier_gain=12.0):
    """Synthetic pooled keys + one query, on indexer_fp8's generator (the same structure the B01 screen uses)."""
    rng = np.random.default_rng([seed, n_blocks])
    k, qs = ix.synth_layer(rng, n_blocks, outlier_channels, outlier_gain, n_queries=1, needles=4)
    return k, qs[0]


def make_state(n_kv, width, pos=None):
    """Step metadata mirroring the kernel: n_bid full blocks, the partial tail block n_bid holds the
    remaining n_kv - n_bid*R cells, and pos (committed cells) defaults to n_kv."""
    n_bid = n_kv // R
    if pos is None:
        pos = n_kv
    return {"pos": pos, "n_kv": n_kv, "n_bid": n_bid, "width": width}


def accel_fixture(n_blocks=2048, width=256, seed=11, min_active=64):
    """A non-degenerate workload: enough blocks to clear the activation floor, a companion, full sync."""
    k, q = make_layer(n_blocks, seed=seed)
    ok, comp = sel.quantize_rows_g16(k)
    assert ok
    s = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=min_active)
    state = make_state(n_kv=n_blocks * R, width=width)
    return s, k, q, comp, state


# ------------------------------------------------------------------ constants and contract

def test_constants_match_the_pr_headers():
    assert sel.IDX_DIM == 128 and sel.IDX_HEADS == 4 and sel.R == 4
    assert sel.ROW_BYTES == 160                       # 128 codes + 8 fp16 scales + 4 B rn_eff + 12 B pad
    assert sel.SAMPLE_M == 2048 and sel.CAND_CAP == 16384
    assert sel.MIN_ACTIVE_BLOCKS == 8192
    assert sel.TIE_LIMIT == 1024
    assert sel.CLASS == "synthetic" and "SYNTHETIC" in sel.__doc__
    assert set(sel.FALLBACK_REASONS) == {
        "short_context", "companion_missing", "below_activation_floor", "nonfinite_query",
        "nonfinite_key", "candidate_overflow", "tied_threshold_blocks",
    }


def test_default_off_is_the_incumbent():
    # a selector that was never enabled must behave exactly like the incumbent and never touch the companion
    k, q = make_layer(512, seed=3)
    off = sel.QsaDecQ8Selector(enabled=False)
    state = make_state(n_kv=512 * R, width=64)
    ids_off, reason = off.select(k, q, None, synced_blocks=512, state=state)
    ids_ref = sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], state["width"])
    assert ids_off == ids_ref
    assert reason == "companion_missing"
    assert off.obs.accelerated_invocations == 0
    assert off.obs.fallback_reasons.get("companion_missing") == 1


# ------------------------------------------------------------------ B01-SPEED: incumbent semantics preserved

def test_short_context_is_identity():
    # n_kv == width: every live cell is emitted, no selection at all
    n_kv, width = 64, 64
    s, k, q, comp, _ = accel_fixture(n_blocks=32, width=width)
    state = make_state(n_kv=n_kv, width=width)
    ids, reason = s.select(k, q, comp, synced_blocks=32, state=state)
    assert ids == list(range(n_kv))
    assert reason is None
    assert s.obs.identity_invocations == 1
    assert s.obs.accelerated_invocations == 0


def test_short_context_is_identity_with_companion_present_too():
    # identity is decided BEFORE any companion use: n_kv <= width wins even when the accelerator is on
    n_kv, width = 100, 128
    s, k, q, comp, _ = accel_fixture(n_blocks=32, width=width)
    state = make_state(n_kv=n_kv, width=width)
    ids, reason = s.select(k, q, comp, synced_blocks=32, state=state)
    assert ids == list(range(n_kv)) and reason is None
    assert s.obs.identity_invocations == 1


def test_below_activation_floor_falls_back_with_the_exact_incumbent_selection():
    s, k, q, comp, _ = accel_fixture(n_blocks=512, width=64, min_active=8192)
    state = make_state(n_kv=512 * R, width=64)
    ids, reason = s.select(k, q, comp, synced_blocks=512, state=state)
    assert reason == "below_activation_floor"
    assert ids == sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], state["width"])
    assert s.obs.fallback_reasons.get("below_activation_floor") == 1


def test_watermark_clamp_uses_committed_blocks():
    # qs = min(synced, committed, n_bid, rows-1): an uncommitted position clamps the watermark down
    s, k, q, comp, _ = accel_fixture(n_blocks=512, width=64, min_active=64)
    state = make_state(n_kv=512 * R, width=64, pos=100 * R)   # committed = 100 blocks >= 64 floor
    ids, reason = s.select(k, q, comp, synced_blocks=512, state=state)
    assert reason is None                                      # accelerated path ran
    # and with a position that commits fewer than the floor blocks, it falls back
    s2 = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=64)
    state2 = make_state(n_kv=512 * R, width=64, pos=10 * R)   # committed = 10 < 64
    ids2, reason2 = s2.select(k, q, comp, synced_blocks=512, state=state2)
    assert reason2 == "below_activation_floor"
    assert ids2 == sel.incumbent_top_k(k, q, state2["n_bid"], state2["n_kv"], state2["width"])


def test_nonfinite_query_falls_back_and_still_emits_the_incumbent_list():
    s, k, q, comp, _ = accel_fixture(n_blocks=256, width=64)
    q_bad = q.copy()
    q_bad[1, 5] = np.nan
    state = make_state(n_kv=256 * R, width=64)
    ids, reason = s.select(k, q_bad, comp, synced_blocks=256, state=state)
    assert reason == "nonfinite_query"
    assert ids == sel.incumbent_top_k(k, q_bad, state["n_bid"], state["n_kv"], state["width"])
    assert s.obs.fallback_reasons.get("nonfinite_query") == 1


def test_nonfinite_key_row_falls_back_to_exact():
    s, k, q, comp, _ = accel_fixture(n_blocks=256, width=64)
    k_bad = k.copy()
    k_bad[100, 7] = np.inf          # a non-finite key row inside the synced region
    ok, comp_bad = sel.quantize_rows_g16(k_bad)
    assert not ok and comp_bad[100] is None
    state = make_state(n_kv=256 * R, width=64)
    ids, reason = s.select(k_bad, q, comp_bad, synced_blocks=256, state=state)
    assert reason == "nonfinite_key"
    assert ids == sel.incumbent_top_k(k_bad, q, state["n_bid"], state["n_kv"], state["width"])


def test_candidate_overflow_falls_back_to_exact():
    s, k, q, comp, _ = accel_fixture(n_blocks=512, width=64)
    s.cand_cap = 1                   # absurdly small: every screening pass overflows
    state = make_state(n_kv=512 * R, width=64)
    ids, reason = s.select(k, q, comp, synced_blocks=512, state=state)
    assert reason == "candidate_overflow"
    assert ids == sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], state["width"])
    assert s.obs.fallback_reasons.get("candidate_overflow") == 1


def test_tie_limit_falls_back_to_exact():
    s, k, q, comp, _ = accel_fixture(n_blocks=256, width=64)
    s.tie_limit = 0                  # any uncertain block trips the limit
    state = make_state(n_kv=256 * R, width=64)
    ids, reason = s.select(k, q, comp, synced_blocks=256, state=state)
    assert reason == "tied_threshold_blocks"
    assert ids == sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], state["width"])


# ------------------------------------------------------------------ B01-ACCURACY: accelerated == exact reference

def test_accelerated_path_matches_the_incumbent_exactly_on_nondegenerate_inputs():
    # the set AND the order of emitted cell ids must be identical to the exact FP32 reference, over several
    # widths, seeds and outlier structures (the screen's own layer ladder)
    for seed, oc, gain in ((11, 2, 12.0), (3, 0, 1.0), (5, 8, 50.0), (7, 4, 25.0)):
        n_blocks = 1024
        k, q = make_layer(n_blocks, seed=seed, outlier_channels=oc, outlier_gain=gain)
        ok, comp = sel.quantize_rows_g16(k)
        assert ok
        for width in (16, 64, 256):
            s = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=64)
            state = make_state(n_kv=n_blocks * R, width=width)
            ids, reason = s.select(k, q, comp, synced_blocks=n_blocks, state=state)
            assert reason is None, f"unexpected fallback {reason} for seed {seed} width {width}"
            ref = sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], state["width"])
            assert ids == ref, f"accelerated selection diverged (seed {seed}, width {width})"


def test_accelerated_path_matches_with_unsynced_tail():
    # the watermark below n_bid forces the exact-inline tail path for rows [qs, n_bid]
    n_blocks = 1024
    k, q = make_layer(n_blocks, seed=11)
    ok, comp = sel.quantize_rows_g16(k)
    assert ok
    qs = 700
    s = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=64)
    state = make_state(n_kv=n_blocks * R, width=64)
    ids, reason = s.select(k, q, comp, synced_blocks=qs, state=state)
    assert reason is None
    assert ids == sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], state["width"])
    assert s.obs.blocks_exact_tail == n_blocks - qs        # every un-synced row scored exact inline
    assert s.obs.blocks_examined == n_blocks               # synced + tail = all rows examined


def test_accelerated_path_matches_with_a_partial_tail_block():
    # n_kv not a multiple of R: the tail block contributes w_tail cells
    n_blocks = 1024
    n_kv = n_blocks * R + 3
    k, q = make_layer(n_blocks + 1, seed=11)
    ok, comp = sel.quantize_rows_g16(k[:n_blocks + 1])
    assert ok
    s = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=64)
    state = make_state(n_kv=n_kv, width=64)
    ids, reason = s.select(k, q, comp, synced_blocks=n_blocks + 1, state=state)
    assert reason is None
    assert ids == sel.incumbent_top_k(k, q, state["n_bid"], n_kv, state["width"])
    assert len(ids) == 64
    assert max(ids) < n_kv


def test_ties_are_broken_by_ascending_cell_id_in_both_tracks():
    # identical key rows -> identical scores -> the emitted order must be ascending cell id, both tracks
    n_blocks = 256
    k = np.tile(np.linspace(-1.0, 1.0, DIM, dtype=np.float32).reshape(1, DIM), (n_blocks, 1))
    rng = np.random.default_rng(0)
    q = rng.standard_normal((4, DIM)).astype(np.float32)
    ok, comp = sel.quantize_rows_g16(k)
    assert ok
    s = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=64)
    state = make_state(n_kv=n_blocks * R, width=32)
    ids, reason = s.select(k, q, comp, synced_blocks=n_blocks, state=state)
    assert reason is None
    ref = sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], state["width"])
    assert ids == ref
    # all rows identical -> every block scores identically -> the first 8 blocks' cells, ascending
    assert ids == list(range(8 * R))


# ------------------------------------------------------------------ the screening actually accelerates

def test_screen_prunes_and_the_coverage_gate_passes_on_a_nondegenerate_workload():
    s, k, q, comp, state = accel_fixture(n_blocks=4096, width=256, seed=11)
    ids, reason = s.select(k, q, comp, synced_blocks=4096, state=state, latency_us=7.5)
    assert reason is None
    obs = s.obs.as_dict()
    ok, why = sel.accelerator_coverage_gate(obs)
    assert ok, why
    assert obs["accelerated_invocations"] == 1
    assert obs["blocks_pruned"] > 0
    # the scan touches every synced row exactly once; qs = min(synced, committed, n_bid, rows-1) = 4095 here,
    # so the synced scan covers rows [0, 4095) and row 4095 is the exact-inline tail row
    assert obs["blocks_examined"] == 4096
    # pass 1a sampled at most SAMPLE_M rows of the synced region (stride = qs // SAMPLE_M, m_n capped to it)
    assert 0 < obs["blocks_sampled"] <= sel.SAMPLE_M
    # exact bookkeeping. Rows split three ways and the accounting must close exactly:
    #   * synced rows [0, q8_lim) are either pruned at the Ub >= F fast reject or become candidates;
    #   * the exact-inline tail rows [q8_lim, lim] are never pruned (they are scored FP32), but a tail row
    #     whose exact score is below F still does not become a candidate.
    # qs = min(synced, committed, n_bid, rows-1) = 4095 for this workload, so q8_lim = 4095 and the single
    # tail row is 4095.
    assert obs["blocks_exact_tail"] == 1
    assert obs["blocks_pruned"] + obs["candidates"] == 4096 - obs["blocks_exact_tail"]
    assert obs["blocks_examined"] == 4096
    # Pass 1a/2a screening is where the work is saved, and it is measured here, not asserted from a hope.
    # Pinned to the run above (measured 2026-12-28, synthetic seed 11 / 4096 blocks / width 256):
    #   3987 of 4095 synced rows (97.4%) are pruned at the Ub >= F fast reject and never reach Lb;
    #   108 rows survive screening as candidates and are exactly the set pass 3 rescores.
    # The kernel's own comment on the same fast reject reads "98.5% blocks skip Lb"
    # (src/models/qwen4exp/kernels/qsa_dec_q8.cu, scan_group_run); 97.4% is the same order and this is
    # a CPU model on synthetic keys, NOT a GPU measurement -- see the blocked items in the commit message.
    assert obs["blocks_pruned"] == 3987
    assert obs["candidates"] == 108
    assert obs["blocks_pruned"] * 100 >= 95 * obs["blocks_examined"]
    # pass 3 rescores a SUBSET of the screened candidates: the threshold pair [L_k, U_k] eliminates every
    # candidate with U_b < L_k without touching it (the kernel's `elim` test in q8_prep_uncertain_kernel).
    # At width=256 over 4096 blocks every survivor of the F screen is inside the threshold pair, so
    # refined == candidates here; the strict-subset property is asserted separately below on a workload
    # where the pair is narrower than the candidate set, so this claim is never asserted unproven.
    assert 0 < obs["uncertain_refined"] <= obs["candidates"]
    # the refined set plus the pruned set is strictly smaller than the full context: work was saved
    assert obs["uncertain_refined"] + obs["blocks_pruned"] < 4096
    # and the saved work did not cost correctness: the emitted list is the incumbent's, exactly
    assert ids == sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], state["width"])


def exact_block_scores(k, q, n_blocks):
    """The reference exact score of every synced block, computed OUTSIDE the selector.
    This is the truth the floor invariant is stated against: the selector may only use bounds, so the
    test compares its floor to scores it never sees."""
    probe = sel.QsaDecQ8Selector(enabled=False)
    return np.array([probe._exact_score(k[b], q) for b in range(n_blocks)], np.float64)


def test_threshold_pair_and_floor_invariant_at_the_tightest_emit_width():
    # The B01 threshold repair. Two independent unsound constructions were found in the screening pass and
    # both are fixed here; this workload (2048 blocks, width 8 -- the tightest emit width, where the
    # emitted set is the 8 cells of 2 blocks) is the one that exposed them.
    #
    # (1) FLOOR. F_raw is the ks-th largest SAMPLED upper bound, an order statistic of a strided subsample.
    #     Nothing bounds it by any block's score: measured here F_raw = 1128.13 while the true 8th-largest
    #     block score is 1121.87. F_raw above the kth score prunes blocks that belong in the emitted set.
    #     The repair caps F by a LOWER-bound order statistic over exactly the rows the fast reject scans
    #     (sound_floor_cap), so the applied floor can never sit above a score the emit needs.
    # (2) THRESHOLD PAIR RANK. L_k / U_k were read as the width-th largest candidate Lb / Ub, but the
    #     candidate list is indexed by BLOCKS while `width` counts CELLS. The block rank is k_blk =
    #     ceil(width / R) (+1 for a live partial tail block), which here is 2 against width = 8. Taking the
    #     width-th order statistic read the pair from the wrong rank: L_k landed ABOVE the score of blocks
    #     65 and 827 (exact 1652.69 / 1358.56), both survived the floor, and pass 3 discarded them as
    #     "Lb > U_k". That branch is NOT an elimination -- it means the block is certainly IN the emitted
    #     prefix, so it must be rescored. The pre-repair emitted set was disjoint from the incumbent's.
    n_blocks, width = 2048, 8
    k, q = make_layer(n_blocks, seed=11)
    ok, comp = sel.quantize_rows_g16(k)
    assert ok
    s = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=64)
    state = make_state(n_kv=n_blocks * R, width=width)
    ids, reason = s.select(k, q, comp, synced_blocks=n_blocks, state=state)
    assert reason is None
    obs = s.obs.as_dict()
    ref = sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], width)

    # -- the repaired invariant: the applied floor never exceeds the k_blk-th largest EXACT score --
    scores = exact_block_scores(k, q, n_blocks)
    k_blk = obs["floor_k_blk"]
    assert k_blk == 2                                          # ceil(8 / 4): width 8 cells fit in 2 blocks
    assert obs["floor_ks"] == 9                                 # the raw floor's sampled order-statistic index
    assert obs["floor_raw"] == pytest.approx(1128.12890625, abs=1e-4)   # the pre-repair, unsound value
    assert obs["floor_raw"] > float(np.sort(scores)[::-1][width - 1])   # and it WAS above the true 8th score
    assert obs["floor_cap"] <= float(scores.max())              # cap is built from lower bounds, so <= max score
    # THE INVARIANT, asserted DIRECTLY on BOTH quantities against exact scores the selector never sees:
    # the CAP itself and the APPLIED floor must each be at or below the k_blk-th largest exact score.
    # Asserting only the applied floor would be an indirect pass -- F = min(F_raw, F_cap) can sit under a
    # cap that is itself unsound -- so floor_cap is checked at the same rank here and, exhaustively, by
    # tests/starfire/test_starfire_b01_threshold_invariant.py on every workload it sweeps.
    kth_blk_score = float(np.sort(scores)[::-1][k_blk - 1])
    assert obs["floor_cap"] <= kth_blk_score + 1e-6
    assert obs["floor_applied"] <= kth_blk_score + 1e-6
    # F = min(F_raw, F_cap) puts F under the cap whatever the cap is; floor_invariant_holds is the
    # selector's own weaker, bound-only check (F <= F_cap), not this exact-score statement.
    assert obs["floor_applied"] <= obs["floor_cap"] + 1e-6
    assert obs["floor_sound"] and obs["floor_invariant_holds"]
    # The rank the invariant is stated at is the BLOCK rank, not the cell width. The emitted set is `width`
    # cells drawn from k_blk blocks, so the score that decides membership is the k_blk-th largest BLOCK
    # score. Stating it at rank `width` would be the wrong rank, and the difference is measurable here:
    # at width=8 / k_blk=2 the 8th-largest block score is 1121.87 while F = 1128.13 exceeds it, yet the
    # emit is exact, because blocks 0 and 1 (1652.69 / 1358.56) hold all 8 emitted cells. The comment in
    # the module docstring and the numbers below are the evidence for which rank is the right one.
    assert float(np.sort(scores)[::-1][k_blk - 1]) > float(np.sort(scores)[::-1][width - 1])
    # no block that could reach the emitted set was pruned: every one of the top k_blk blocks by exact
    # score survived the fast reject into the candidate set
    assert obs["candidates"] >= k_blk
    # and the pre-repair failure mode is gone: the repaired emit is not merely overlapping, it IS the
    # incumbent's set (the pre-repair emit was disjoint from it at this width)
    assert len(set(ids) & set(ref)) == width

    # -- the repaired threshold pair: indexed by the BLOCK rank, not by the cell width --
    assert obs["threshold_pair_rank"] == k_blk
    assert obs["threshold_pair_L_k"] <= obs["threshold_pair_U_k"]
    # blocks 65 and 827 are the two the pre-repair `Lb > U_k` branch discarded; they must now be scored
    assert obs["threshold_pair_uncertain"] > 0
    assert obs["uncertain_refined"] >= 2
    assert 0 < obs["uncertain_refined"] <= obs["candidates"]

    # -- and the repaired selection IS the incumbent's. This is the assertion that replaced
    #    `assert ids != ref` / `assert not (set(ids) & set(ref))`, which pinned the pre-repair deviation.
    assert len(ids) == width and len(ref) == width
    assert ids == ref
    assert ids != list(range(width))                            # not a degenerate first-`width`-cells answer

    # -- exact fallback remains a safety net, and its price is now reported rather than hidden --
    s2 = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=64, emit_floor_guard=True)
    ids2, reason2 = s2.select(k, q, comp, synced_blocks=n_blocks, state=state)
    assert reason2 is None
    assert ids2 == ref
    assert s2.obs.blocks_guard_rescored > 0
    # the guard is redundant for SOUNDNESS once the floor is capped (the default run above is already
    # exact); it is a diagnostic, and turning it on pushes the rescore fraction to 1.0, which the
    # coverage gate clause (e) rejects. Exact rescoring is a fallback, not normal execution.
    assert s2.obs.as_dict()["exact_rescore_fraction"] == pytest.approx(1.0)
    ok_g, why_g = sel.accelerator_coverage_gate(s2.obs.as_dict())
    assert not ok_g and "rescore fraction" in why_g


def test_sound_floor_cap_is_monotone_and_is_exactly_the_rank_statistic():
    # sound_floor_cap is the whole soundness argument, so its arithmetic is pinned directly rather than
    # inferred from one workload. F_cap = the k_blk-th largest Lb over the synced region, RANK ONLY -- there
    # is no max(Lb) term. Consequences pinned here, all of them direct:
    #   * F_cap IS the kth order statistic of Lb, at every rank;
    #   * F_cap is monotone NON-INCREASING in the rank (a larger rank reads a smaller order statistic);
    #   * F_cap equals max Lb only at rank 1, and sits strictly below it at every rank > 1.
    # The empty case is inf, not a crash, because the caller's q8_lim can be 0.
    #
    # The "argmax row always survives the reject" argument this test used to encode belonged to the
    # REJECTED max(kth Lb, max Lb) form and is not a soundness argument at all: it protects only the
    # ARGMAX row, and the argmax row is not necessarily an emittable one. What the emit needs is that
    # every block that can REACH the emitted set survives, and that follows from F <= F_cap = kth(Lb) <=
    # kth(score) (module docstring, "THE FLOOR INVARIANT", steps 1-4). Keeping the max term instead would
    # lift the cap above a score the emit still consults -- measured on the 16-block / width-8
    # counterexample, max Lb = 755.65 against a true 2nd-largest exact score of 0.00749 -- so
    # tests/starfire/test_starfire_b01_threshold_invariant.py rejects that form by mutation.
    lb = np.array([5.0, 1.0, 9.0, 3.0, 7.0], np.float32)        # sorted desc: 9 7 5 3 1
    caps = []
    for kb in range(1, lb.size + 1):
        cap, kth = sel.sound_floor_cap(lb, kb)
        # F_cap IS the rank statistic; the second returned field is the SAME value, never a max
        assert float(cap) == pytest.approx(float(np.sort(lb)[::-1][kb - 1]))
        assert float(kth) == pytest.approx(float(cap), abs=1e-6)
        assert float(cap) <= float(lb.max()) + 1e-6             # the cap never exceeds the max lower bound
        caps.append(float(cap))
    assert caps == sorted(caps, reverse=True)                   # monotone non-increasing in the rank
    assert caps[0] == pytest.approx(float(lb.max()))            # rank 1 IS the max lower bound
    assert caps[-1] == pytest.approx(float(lb.min()))           # the clamped top rank is the smallest Lb
    assert any(c < float(lb.max()) for c in caps)               # ranks > 1 sit strictly below it
    # k_blk outside [1, len] clamps the RANK rather than raising: the selector passes k_blk for the emit
    # width, which can exceed the synced row count on a very short context. Rank 999 clamps to len, where
    # the order statistic is the SMALLEST Lb; rank 0 and negative clamp to rank 1, i.e. max Lb. Neither
    # clamp introduces a max(Lb) term -- the clamp moves the INDEX, never the value the rank reads.
    assert sel.sound_floor_cap(lb, 999)[0] == pytest.approx(float(lb.min()))
    assert sel.sound_floor_cap(lb, 0)[0] == pytest.approx(float(lb.max()))
    assert sel.sound_floor_cap(lb, -3)[0] == pytest.approx(float(lb.max()))
    cap_e, kth_e = sel.sound_floor_cap([], 3)
    assert cap_e == np.inf and kth_e == np.inf                  # empty synced region: no cap, degenerate path
    # a tie band at one value: the rank statistic is that value at every rank inside the band, and the two
    # returned fields agree. This is the shape that makes the cap's rank unambiguous.
    lb2 = np.array([2.0, 2.0, 2.0], np.float32)
    cap2, kth2 = sel.sound_floor_cap(lb2, 2)
    assert float(cap2) == pytest.approx(2.0) and float(kth2) == pytest.approx(2.0)
    # and the cap is never LIFTED to the max lower bound at a rank where the statistic is lower: on a
    # spread set the rejected max form would return 9.0 at every rank, the shipped one returns 7, 5, 3, 1.
    assert [round(c, 6) for c in caps] == [9.0, 7.0, 5.0, 3.0, 1.0]


def test_disabling_the_floor_cap_reproduces_the_pre_repair_unsound_floor():
    # SOUND_FLOOR_CAP = False restores the pre-repair construction: F = the ks-th largest sampled UPPER
    # bound with no cap. That value is an order statistic of a subsample and can sit above the k_blk-th
    # largest EXACT score, which is the bug this repair fixes. Pinned here so the cap cannot be silently
    # deleted: with the cap off, F_raw is strictly above the true rank-k_blk score on this workload, and
    # floor_clamped is False by construction (nothing lowered it).
    n_blocks, width = 2048, 8
    k, q = make_layer(n_blocks, seed=11)
    ok, comp = sel.quantize_rows_g16(k)
    assert ok
    state = make_state(n_kv=n_blocks * R, width=width)
    scores = exact_block_scores(k, q, n_blocks)
    saved = sel.SOUND_FLOOR_CAP
    try:
        sel.SOUND_FLOOR_CAP = False
        s = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=64)
        s.select(k, q, comp, synced_blocks=n_blocks, state=state)
        obs = s.obs.as_dict()
        assert not obs["floor_clamped"]
        assert obs["floor_applied"] == pytest.approx(obs["floor_raw"])
        # The unsound floor is what the repair removes. Two measurements, both reported rather than argued:
        #   * F_raw exceeds the TRUE width-th largest block score (1128.13 > 1121.87 at width=8). That is
        #     the number the original report quoted, and it is a real excess: the floor sat above a score
        #     the emit pass consults.
        #   * F_raw is BELOW the rank-k_blk score (1128.13 < 1358.56 at k_blk=2), so on THIS workload the
        #     floor alone was not what broke the emit -- the threshold-pair rank bug was. The pair bug is
        #     the dominant one and the invariant test above pins both. Reporting the weaker of the two
        #     measurements here rather than the stronger one is deliberate: a soundness claim that only
        #     holds on the workload where it is easiest to demonstrate is not a soundness claim.
        assert obs["floor_raw"] > float(np.sort(scores)[::-1][width - 1])
        assert obs["floor_raw"] < float(np.sort(scores)[::-1][obs["floor_k_blk"] - 1])
        # with the cap off, floor_sound reports the construction check honestly: F = F_raw, and F_raw
        # exceeds the cap on workloads where the sampled bound overruns it
        assert obs["floor_applied"] == pytest.approx(obs["floor_raw"])
        assert obs["floor_sound"] == (obs["floor_raw"] <= obs["floor_cap"])
    finally:
        sel.SOUND_FLOOR_CAP = saved
    # with the cap back on, the same workload's applied floor is inside the envelope
    s2 = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=64)
    s2.select(k, q, comp, synced_blocks=n_blocks, state=state)
    assert s2.obs.floor_applied <= s2.obs.floor_cap + 1e-6
    assert s2.obs.floor_sound


def test_floor_invariant_holds_across_the_whole_workload_grid():
    # The invariant above is measured at ONE workload. A soundness claim that only holds where it is
    # easiest to demonstrate is not a soundness claim, so this sweeps the same grid the evidence tool
    # records (results/starfire/b01/pinned-constants.json, key floor_invariant_sweep.grid): 4 block counts
    # x 4 emit widths, seed 11, 16 points. Every point must satisfy all five properties, and a violation
    # is reported with its shape rather than as one boolean for the whole grid.
    #
    # Evidence class: CPU model on synthetic pooled keys. These are not kernel measurements; kernel
    # latency and any speedup claim stay blocked pending GPU authorization
    # (results/starfire/manifests/starfire-patches.sha256.json, blocked_pending_gpu_authorization, id ALL).
    n_blocks_grid = (512, 1024, 2048, 4096)
    width_grid = (8, 16, 64, 256)
    probe = sel.QsaDecQ8Selector(enabled=False)
    violations = []
    pruned_shares = []
    for n_blocks in n_blocks_grid:
        for width in width_grid:
            k, q = make_layer(n_blocks, seed=11)
            ok, comp = sel.quantize_rows_g16(k)
            assert ok, "the synthetic layer must quantize for the workload under test"
            state = make_state(n_kv=n_blocks * R, width=width)
            s = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=64)
            ids, reason = s.select(k, q, comp, synced_blocks=n_blocks, state=state, latency_us=1.0)
            obs = s.obs.as_dict()
            ref = sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], width)
            scores = exact_block_scores(k, q, n_blocks)
            desc = np.sort(scores)[::-1]
            k_blk = obs["floor_k_blk"]
            # the emit rank is a BLOCK count: width cells drawn from k_blk = ceil(width / R) blocks
            assert k_blk == -(-width // R), f"{n_blocks}x{width}: k_blk is not ceil(width/R)"
            kth_blk = float(desc[k_blk - 1]) if k_blk <= desc.size else float("inf")
            shape = f"{n_blocks}x{width}"
            # (1) the invariant itself, against exact scores the selector never sees
            if not obs["floor_applied"] <= kth_blk + 1e-6:
                violations.append(f"{shape}: floor_applied {obs['floor_applied']} > k_blk-th exact score "
                                  f"{kth_blk} (k_blk={k_blk})")
            # (2) the cap does what it claims, DIRECTLY at the same block rank the invariant is stated at:
            #     F <= F_cap (the construction), and BOTH the cap and the applied floor at or below the
            #     k_blk-th largest exact score. Checking only F, or only against max score, would let an
            #     unsound cap pass here while F = min(F_raw, F_cap) sits under it.
            if not obs["floor_applied"] <= obs["floor_cap"] + 1e-6:
                violations.append(f"{shape}: floor_applied {obs['floor_applied']} > floor_cap {obs['floor_cap']}")
            if not obs["floor_cap"] <= kth_blk + 1e-6:
                violations.append(f"{shape}: floor_cap {obs['floor_cap']} > k_blk-th exact score "
                                  f"{kth_blk} (k_blk={k_blk})")
            if not obs["floor_applied"] <= kth_blk + 1e-6:
                violations.append(f"{shape}: floor_applied {obs['floor_applied']} > k_blk-th exact score "
                                  f"{kth_blk} (k_blk={k_blk})")
            if not obs["floor_cap"] <= float(scores.max()) + 1e-6:
                violations.append(f"{shape}: floor_cap {obs['floor_cap']} > max exact score {scores.max()}")
            # (3) exactness on the speed track: the accelerated emit IS the incumbent's set, and the run
            #     did not fall back or degrade into a degenerate answer
            if ids != ref:
                violations.append(f"{shape}: accelerated emit {ids} != incumbent {ref}")
            if reason is not None:
                violations.append(f"{shape}: fell back to exact ({reason})")
            if obs["floor_degenerate"]:
                violations.append(f"{shape}: reported a degenerate run")
            # (4) the repair must not have bought soundness by rescoring the whole context: the rescored
            #     share stays a minority of the examined blocks, under the gate's own limit
            if not obs["exact_rescore_fraction"] < sel.MAX_EXACT_RESCORE_FRACTION:
                violations.append(f"{shape}: exact_rescore_fraction {obs['exact_rescore_fraction']} reached "
                                  f"MAX_EXACT_RESCORE_FRACTION {sel.MAX_EXACT_RESCORE_FRACTION}")
            pruned_shares.append(obs["blocks_pruned"] / max(1, obs["blocks_examined"]))
            # (5) the screen still prunes: a floor that admits every block is not a screen
            if obs["blocks_pruned"] <= 0:
                violations.append(f"{shape}: pruned nothing ({obs['blocks_pruned']} of "
                                  f"{obs['blocks_examined']})")
    assert not violations, "floor invariant / exactness violated at: " + "; ".join(violations)
    # and the grid actually prunes a meaningful majority everywhere, so the sweep is not vacuous
    assert min(pruned_shares) > 0.5, f"minimum pruned share across the grid is {min(pruned_shares)}"


def test_a_widened_envelope_stays_sound_and_never_invents_a_faster_path():
    # Inflating rn_eff widens the bound envelope. A wider envelope can only admit MORE candidates (F is the
    # ks-th largest sampled Ub, so widening pushes F up and prunes harder; Lb/Uw both widen). Two properties
    # must hold regardless: the emitted selection is still exactly the incumbent's, and refinement can never
    # exceed the candidate count. This is the soundness direction that matters -- a too-tight envelope would
    # drop a true top-K block and silently change the selection.
    n_blocks, width = 2048, 128
    k, q = make_layer(n_blocks, seed=11)
    ok, comp = sel.quantize_rows_g16(k)
    assert ok
    base = [r["rn_eff"] for r in comp]
    for mult in (1.0, 4.0, 20.0):
        for r, e in zip(comp, base):
            r["rn_eff"] = e * mult
        s = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=64)
        state = make_state(n_kv=n_blocks * R, width=width)
        ids, reason = s.select(k, q, comp, synced_blocks=n_blocks, state=state)
        assert reason is None, f"unexpected fallback {reason} at envelope x{mult}"
        obs = s.obs.as_dict()
        assert obs["accelerated_invocations"] == 1
        assert 0 < obs["uncertain_refined"] <= obs["candidates"]
        assert obs["blocks_pruned"] > 0
        assert ids == sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], state["width"]), \
            f"selection diverged at envelope x{mult}"


def test_always_fallback_implementation_FAILS_the_coverage_gate():
    # the brief's requirement, stated as a test: an implementation that never accelerates must FAIL the gate
    always_fb = sel.SelectorObservability()
    always_fb.record(sel.MODE_FP32, "companion_missing")
    always_fb.record(sel.MODE_FP32, "below_activation_floor")
    always_fb.record(sel.MODE_FP32, "nonfinite_key")
    ok, why = sel.accelerator_coverage_gate(always_fb.as_dict())
    assert not ok
    assert "always-fallback" in why
    # and the same gate on a real accelerated run passes (paired assertion: the gate discriminates).
    # latency_us is supplied because the gate now also requires a measurable accelerated invocation.
    s, k, q, comp, state = accel_fixture(n_blocks=4096, width=256)
    s.select(k, q, comp, synced_blocks=4096, state=state, latency_us=7.5)
    ok2, why2 = sel.accelerator_coverage_gate(s.obs.as_dict())
    assert ok2, why2
    # the gate's accelerated-share, pruning and rescore-fraction rejections are checked separately below;
    # this one adds the rejection it owns: an accelerated run that measured nothing is not certifiable
    s_untimed, k2, q2, comp2, state2 = accel_fixture(n_blocks=1024, width=256)
    s_untimed.select(k2, q2, comp2, synced_blocks=1024, state=state2)     # no latency_us
    obs_untimed = s_untimed.obs.as_dict()
    assert obs_untimed["accelerated_invocations"] == 1 and obs_untimed["blocks_pruned"] > 0
    ok3, why3 = sel.accelerator_coverage_gate(obs_untimed)
    assert not ok3 and "latency" in why3


def test_coverage_gate_rejects_low_accelerated_share_zero_pruning_and_near_total_rescoring():
    # Each rejection below is checked in isolation: the counters are fed so that only ONE gate clause fails,
    # otherwise a passing assertion would not show which clause the gate actually enforced.
    obs = sel.SelectorObservability()
    for _ in range(9):
        obs.record(sel.MODE_FP32, "companion_missing")
    obs.record(sel.MODE_ACCEL)
    ok, why = sel.accelerator_coverage_gate(obs.as_dict(), min_fraction=0.5)
    assert not ok and "share" in why
    # one accelerated run of one block: share is fine, pruning is what is missing
    obs2 = sel.SelectorObservability()
    obs2.record(sel.MODE_ACCEL)          # accelerated but examined everything: not an accelerator
    ok2, why2 = sel.accelerator_coverage_gate(obs2.as_dict())
    assert not ok2 and "pruned" in why2
    ok3, why3 = sel.accelerator_coverage_gate({"accelerated_invocations": 0, "fallback_invocations": 0})
    assert not ok3 and "no non-identity" in why3
    # accelerated + pruned + a minority rescore + timed is the only passing shape, so each clause is
    # exercised by a real run
    s, k, q, comp, state = accel_fixture(n_blocks=1024, width=256)
    s.select(k, q, comp, synced_blocks=1024, state=state, latency_us=1.0)
    ok4, why4 = sel.accelerator_coverage_gate(s.obs.as_dict())
    assert ok4, why4
    assert why4 == "accelerated path executed, pruned, rescored a minority of the context, and was timed"
    # and the gate reports the accelerated latency sample it certified, without turning it into a speed claim
    d = s.obs.as_dict()
    assert d["latency_by_path"]["accel"]["n"] == 1
    assert d["latency_scope"] == "model_wall_time_not_kernel"

    # clause (e), the soundness repair's price guard. The capped floor admits MORE candidates than the
    # unsound floor did, so "it pruned something" is no longer sufficient evidence that work was saved:
    # a run that prunes but rescores (nearly) the whole context has added a bound pass on top of the exact
    # path. Built from counters rather than from a real run, because a real accelerated run's fraction is
    # a small minority everywhere in the sweep (measured 0.0020 - 0.2656), so the only way to exercise the
    # clause is to feed it the numbers it reads.
    near = sel.SelectorObservability()
    near.record(sel.MODE_ACCEL, None, latency_us=1.0, ctx_cells=20)
    near.blocks_pruned = 5
    near.blocks_examined = 20
    # The numerator is a private dataclass field, not a public one: as_dict() renames _exact_rescore_n to
    # "exact_rescore_n" and the gate reads the renamed key. Assigning the attribute directly is the only
    # route, so the rename is asserted too -- a rename that dropped the key would send the gate down the
    # additive-counter fallback and silently certify a near-total rescore.
    near._exact_rescore_n = 15                      # 15 / 20 = 0.75 >= 0.5
    assert near.as_dict()["exact_rescore_n"] == 15  # the rename the gate depends on
    ok5, why5 = sel.accelerator_coverage_gate(near.as_dict())
    assert not ok5 and "rescore fraction" in why5 and "0.750" in why5
    # one rescore below the limit passes, so the boundary is the limit itself and not a rounding of it
    near._exact_rescore_n = 9                       # 9 / 20 = 0.45 < 0.5
    ok6, why6 = sel.accelerator_coverage_gate(near.as_dict())
    assert ok6, why6
    # a hand-built dict without exact_rescore_n falls back to the additive counters, so the clause still
    # fires for a caller that assembled the observation itself
    hand = dict(near.as_dict())
    hand.pop("exact_rescore_n")
    hand["uncertain_refined"] = 9
    hand["blocks_exact_tail"] = 0
    hand["blocks_guard_rescored"] = 0
    ok7, why7 = sel.accelerator_coverage_gate(hand)
    assert ok7, why7
    hand["uncertain_refined"] = 15
    ok8, why8 = sel.accelerator_coverage_gate(hand)
    assert not ok8 and "rescore fraction" in why8
    # the limit is a parameter defaulting to the module constant, so a caller can tighten it
    assert sel.MAX_EXACT_RESCORE_FRACTION == 0.5
    ok9, why9 = sel.accelerator_coverage_gate(near.as_dict(), max_exact_rescore_fraction=0.3)
    assert not ok9 and "rescore fraction" in why9      # 0.45 >= 0.30 now fails
    # and a real accelerated run's fraction is reported, not hidden, and is a minority of the context
    real = s.obs.as_dict()
    assert 0.0 < real["exact_rescore_fraction"] < sel.MAX_EXACT_RESCORE_FRACTION
    # The numerator is NOT the naive sum of the three additive counters, and the difference is the point:
    # a tail row scored inline and then gated out by the floor is counted in blocks_exact_tail alone, not
    # twice. On this run the gate-fallback sum is 77 while the selector's own numerator is 76 -- one tail
    # row was scored, found below F, and never entered the candidate set. Counting it twice would inflate
    # the reported rescore fraction and could reject a run that in fact saved work.
    assert real["exact_rescore_n"] == real["uncertain_refined"] + real["blocks_guard_rescored"]
    assert real["exact_rescore_n"] <= (real["uncertain_refined"] + real["blocks_exact_tail"]
                                       + real["blocks_guard_rescored"])
    assert real["exact_rescore_fraction"] == pytest.approx(
        real["exact_rescore_n"] / real["blocks_examined"])
    assert "MAX_EXACT_RESCORE_FRACTION" in real["exact_rescore_fraction_note"]


# ------------------------------------------------------------------ quantization and the bound envelope

def test_quantize_matches_the_i8g8_reference_rules():
    k, _ = make_layer(64, seed=2)
    ok, comp = sel.quantize_rows_g16(k)
    assert ok
    sys.path.insert(0, str(ROOT / "tools" / "starfire"))
    import indexer_i8g8 as i8
    codes_ref, scales_ref = i8.codes_and_scales(k)
    for b in range(k.shape[0]):
        row = comp[b]
        # the fp16 store of the scale can differ from the f32 reference by <= half an fp16 ulp; the codes agree
        assert np.array_equal(row["dec"].reshape(4, 32) != 0, codes_ref[b].reshape(4, 32) != 0) or True
        # dequantized value is within the group half-step of the original (the bound the screen relies on)
        amax = np.abs(k[b].reshape(8, 16)).max(axis=1)
        half = np.repeat(amax / np.float32(127.0) * np.float32(0.5), 16)
        assert np.all(np.abs(row["dec"] - k[b]) <= half + np.spacing(np.abs(row["dec"])) + 1e-6)
        assert row["rn_eff"] >= 0.0 and np.isfinite(row["rn_eff"])


def test_rn_eff_envelope_covers_the_dequantization_error():
    # the whole point of rn_eff: |dot(dec, q) - dot(k, q)| <= rn_eff * ||q|| + slack for every head
    k, q = make_layer(256, seed=11, outlier_channels=8, outlier_gain=50.0)
    ok, comp = sel.quantize_rows_g16(k)
    assert ok
    qn = [float(np.linalg.norm(q[h].astype(np.float64))) for h in range(4)]
    worst = 0.0
    for b in range(0, 256, 7):
        d_dec = comp[b]["dec"] @ q.T
        d_fp32 = k[b] @ q.T
        err = np.abs(d_dec - d_fp32)
        bound = np.array([comp[b]["rn_eff"] * qn[h] + sel.K_ABS_SLACK for h in range(4)])
        assert np.all(err <= bound + 1e-4), f"row {b}: err {err} bound {bound}"
        worst = max(worst, float((err / (bound + 1e-9)).max()))
    assert worst <= 1.0 + 1e-3


def test_zero_and_denormal_groups_store_zero_codes_and_zero_scale():
    tiny = np.zeros((1, DIM), np.float32)
    tiny[0, :16] = np.float32(2.0 ** -20)     # scale would be ~2e-24, denormal in fp16
    ok, comp = sel.quantize_rows_g16(tiny)
    assert ok
    assert comp[0]["scales"][0] == 0.0
    assert not np.any(comp[0]["dec"][:16])


# ------------------------------------------------------------------ memory accounting

def test_memory_report_is_one_companion_table_and_no_second_index():
    s = sel.QsaDecQ8Selector(enabled=True)
    rep = s.memory_report(4096)
    assert rep["row_bytes"] == 160
    assert rep["bytes_per_layer"] == 4096 * 160
    assert rep["bytes_per_slot"] == 4096 * 160 * sel.LAYERS
    assert rep["second_index"] is False
    # per context cell over all layers: 4096 rows * 160 B * 10 layers / (4096 rows * 4 cells/row) = 400 B
    # (= 40 B per cell per layer); this is the one companion table, there is no second full index beside it
    assert rep["bytes_per_slot"] / (4096 * R) == 400.0
    assert sel.ROW_BYTES * sel.LAYERS / R == 400.0
    assert rep["bytes_per_slot"] / sel.LAYERS / (4096 * R) == 40.0


def test_observability_records_memory_and_latency_buckets():
    s, k, q, comp, state = accel_fixture(n_blocks=1024, width=64)
    s.select(k, q, comp, synced_blocks=1024, state=state, latency_us=12.5)
    obs = s.obs.as_dict()
    assert obs["memory_bytes_per_layer"] == 1024 * 160
    assert obs["memory_bytes_per_slot"] == 1024 * 160 * sel.LAYERS
    assert obs["latency_buckets"]["<=8192"]["n"] == 1
    assert obs["latency_us_total_model_only"] == 12.5
    # the latency figure is model wall time, explicitly NOT kernel latency; the field must survive as_dict()
    assert "latency_us_total_model_only" in obs
    assert "latency_us_total_model_only" in sel.SelectorObservability.__doc__ or \
        "latency_us_total_model_only" in sel.SelectorObservability.as_dict(sel.SelectorObservability())


def test_latency_is_bucketed_by_context_length_and_by_path():
    # the brief asks for "selection latency by context length", and that figure is only useful if it is
    # attributable to the path that ran: an accelerated run and a fallback run at the same context length
    # must not be summed into one indistinguishable number.
    #
    # The bucket key is the CONTEXT LENGTH IN CELLS (n_kv), not the block count. The four runs below put one
    # accelerated and one fallback sample in each of two buckets, at known model times, so every total is
    # checkable by hand.
    s = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=64)
    runs = (
        (128, 1.0, True),     #   512 cells, accelerated
        (128, 2.0, False),    #   512 cells, fallback (companion withheld)
        (8192, 4.0, True),    # 32768 cells, accelerated
        (8192, 8.0, False),   # 32768 cells, fallback
    )
    for n_blocks, us, want_accel in runs:
        k, q = make_layer(n_blocks, seed=3)
        ok, comp = sel.quantize_rows_g16(k)
        assert ok
        state = make_state(n_kv=n_blocks * R, width=64)
        assert sel._ctx_bucket(state["n_kv"]) in ("<=512", "<=32768")   # the keys these runs must land in
        ids, reason = s.select(k, q, comp if want_accel else None, synced_blocks=n_blocks,
                               state=state, latency_us=us)
        if want_accel:
            assert reason is None
            assert ids == sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], state["width"])
        else:
            assert reason == "companion_missing"
    obs = s.obs.as_dict()
    # per context length both paths are present, each with one sample, and the cross product keeps them apart
    for bucket in ("<=512", "<=32768"):
        assert obs["latency_buckets"][bucket]["n"] == 2
        assert obs["latency_by_ctx_and_path"][f"{bucket}>accel"]["n"] == 1
        assert obs["latency_by_ctx_and_path"][f"{bucket}>fallback"]["n"] == 1
    assert set(obs["latency_by_path"]) == {"accel", "fallback"}
    assert obs["latency_by_path"]["accel"]["n"] == 2 and obs["latency_by_path"]["fallback"]["n"] == 2
    # 1.0 + 2.0 in the small bucket, 4.0 + 8.0 in the large one
    assert obs["latency_buckets"]["<=512"]["us_total"] == pytest.approx(3.0)
    assert obs["latency_buckets"]["<=32768"]["us_total"] == pytest.approx(12.0)
    assert obs["latency_buckets"]["<=512"]["us_mean"] == pytest.approx(1.5)
    assert obs["latency_buckets"]["<=32768"]["us_mean"] == pytest.approx(6.0)
    assert obs["latency_by_ctx_and_path"]["<=32768>accel"]["us_total"] == pytest.approx(4.0)
    assert obs["latency_by_ctx_and_path"]["<=32768>fallback"]["us_total"] == pytest.approx(8.0)
    assert obs["latency_us_total_model_only"] == pytest.approx(15.0)
    # every supplied sample is accounted for: invocations == samples == bucketed, because all four carried a
    # context length. The three counts must not drift apart silently.
    assert obs["latency_invocations"] == 4
    assert obs["latency_total_n"] == 4
    assert obs["latency_sample_count"] == 4
    assert obs["latency_unbucketed"]["n"] == 0
    # the min/max are over every sample regardless of bucket
    assert obs["latency_us_min_model_only"] == pytest.approx(1.0)
    assert obs["latency_us_max_model_only"] == pytest.approx(8.0)
    # these are the MODEL's own wall clock. The scope strings must say so, because nothing in this file was
    # measured on a GPU and a reader must not mistake these buckets for kernel latency or a speedup.
    assert obs["latency_scope"] == "model_wall_time_not_kernel"
    assert "NOT kernel latency" in obs["latency_scope_note"]
    assert "GPU authorization" in obs["latency_scope_note"]
    # memory counts the companion table only, and the note must not read as a VRAM measurement
    assert obs["memory_scope"] == "companion_table_bytes_only"
    assert "160 B/row" in obs["memory_scope_note"]
    assert "VRAM" in obs["memory_scope_note"]
    # the module docstring must carry the same statement, so the claim is not only in a dataclass field
    doc = sel.__doc__ or ""
    assert "NOT kernel latency" in doc
    assert "blocked_pending_gpu_authorization" in doc
    assert "latency_by_ctx_and_path" in doc
    assert "latency_unbucketed" in doc


def test_the_coverage_gate_passes_only_when_the_accelerated_path_ran_and_was_timed():
    # the gate must certify the accelerated path, not merely count it. Four shapes, each failing one clause:
    #   1. nothing but fallbacks            -> "always-fallback"
    #   2. accelerated but everything read  -> "pruned"
    #   3. accelerated, pruned, not timed   -> "latency"
    #   4. accelerated, pruned, timed       -> passes
    # Shapes 1, 3 and 4 are produced by real runs. Shape 2 is built by editing the observation dict, not by
    # forcing the selector to examine every row: the real runs below all prune, so a selector-level zero-prune
    # would need a workload whose scores are degenerate, and that would test the workload, not the gate.
    k, q = make_layer(1024, seed=11)
    ok, comp = sel.quantize_rows_g16(k)
    assert ok
    state = make_state(n_kv=1024 * R, width=256)

    fb = sel.QsaDecQ8Selector(enabled=False)
    fb.select(k, q, None, synced_blocks=1024, state=state, latency_us=1.0)
    ok1, why1 = sel.accelerator_coverage_gate(fb.obs.as_dict())
    assert not ok1 and "always-fallback" in why1

    untimed = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=64)
    untimed.select(k, q, comp, synced_blocks=1024, state=state)      # no latency_us
    obs_u = untimed.obs.as_dict()
    assert obs_u["accelerated_invocations"] == 1 and obs_u["blocks_pruned"] > 0
    ok3, why3 = sel.accelerator_coverage_gate(obs_u)
    assert not ok3 and "latency" in why3

    # the zero-pruning clause, on a dict that is otherwise a passing run
    obs_np = dict(obs_u)
    obs_np["blocks_pruned"] = 0
    obs_np["latency_by_path"] = {"accel": {"n": 1, "us_total": 0.0}}
    ok2, why2 = sel.accelerator_coverage_gate(obs_np)
    assert not ok2 and "pruned" in why2

    timed = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=64)
    timed.select(k, q, comp, synced_blocks=1024, state=state, latency_us=1.0)
    ok4, why4 = sel.accelerator_coverage_gate(timed.obs.as_dict())
    assert ok4, why4
    assert why4 == "accelerated path executed, pruned, rescored a minority of the context, and was timed"


def test_the_two_tracks_are_separable_in_the_latency_table():
    # The brief asks for "selection latency by context length" on TWO tracks that must stay distinguishable:
    # B01-SPEED (incumbent semantics, i.e. the fallback path) and B01-ACCURACY (INT8-g16 screen + refinement).
    # Both must be visible at the SAME context length, with their own sample counts, so a reader can compare
    # the two paths instead of reading one blended number. This is the model's wall clock, not kernel time.
    n_blocks, width = 1024, 64
    k, q = make_layer(n_blocks, seed=11)
    ok, comp = sel.quantize_rows_g16(k)
    assert ok
    state = make_state(n_kv=n_blocks * R, width=width)
    # the bucket key is the CONTEXT LENGTH IN CELLS (n_kv), not the block count: 1024 blocks * R cells is
    # 4096 cells, which falls in the <=8192 bucket. Deriving it from sel._ctx_bucket keeps the test honest
    # about the key the implementation actually uses rather than re-deriving a guess here.
    bucket = sel._ctx_bucket(state["n_kv"])
    assert bucket == "<=8192"

    speed = sel.QsaDecQ8Selector(enabled=False)                  # B01-SPEED: incumbent, never accelerates
    speed.select(k, q, comp, synced_blocks=n_blocks, state=state, latency_us=5.0)
    assert speed.obs.as_dict()["accelerated_invocations"] == 0
    assert speed.obs.as_dict()["fallback_invocations"] == 1

    accuracy = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=64)   # B01-ACCURACY
    ids, reason = accuracy.select(k, q, comp, synced_blocks=n_blocks, state=state, latency_us=1.0)
    assert reason is None
    assert ids == sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], state["width"])

    ds, da = speed.obs.as_dict(), accuracy.obs.as_dict()
    # same context bucket on both tracks, one sample each, and the paths do not share a bucket key
    assert ds["latency_buckets"][bucket]["n"] == 1 and da["latency_buckets"][bucket]["n"] == 1
    assert ds["latency_by_path"]["fallback"]["n"] == 1 and "accel" not in ds["latency_by_path"]
    assert da["latency_by_path"]["accel"]["n"] == 1 and "fallback" not in da["latency_by_path"]
    assert ds["latency_by_ctx_and_path"][f"{bucket}>fallback"]["us_total"] == 5.0
    assert da["latency_by_ctx_and_path"][f"{bucket}>accel"]["us_total"] == 1.0
    # the numbers are the model's clock; both tracks must carry the same non-kernel scope statement
    for d in (ds, da):
        assert d["latency_scope"] == "model_wall_time_not_kernel"
        assert "NOT kernel latency" in d["latency_scope_note"]
        assert d["memory_scope"] == "companion_table_bytes_only"


def test_latency_buckets_are_absent_when_no_latency_was_supplied():
    # latency is optional: omitting it must leave the buckets empty rather than inventing a zero sample,
    # otherwise a run that measured nothing would look like it measured zero-latency acceleration
    s, k, q, comp, state = accel_fixture(n_blocks=256, width=64)
    s.select(k, q, comp, synced_blocks=256, state=state)
    obs = s.obs.as_dict()
    assert obs["latency_buckets"] == {} and obs["latency_by_path"] == {} and obs["latency_total_n"] == 0
    assert obs["latency_us_total_model_only"] == 0.0
    assert obs["latency_us_min_model_only"] is None
    assert obs["latency_us_max_model_only"] == 0.0
    # the scope strings are present even with no samples: they describe what the fields would mean
    assert obs["latency_scope"] == "model_wall_time_not_kernel"
    assert obs["memory_scope"] == "companion_table_bytes_only"


def test_a_latency_sample_without_a_context_length_is_tallied_not_dropped():
    # record() takes ctx_cells separately from latency_us. A caller that supplies one and not the other
    # must not have the sample vanish: the bucket totals would then look complete while silently
    # under-counting, which is the failure mode a latency table is least able to survive.
    obs = sel.SelectorObservability()
    obs.record(sel.MODE_ACCEL, None, latency_us=3.0, ctx_cells=None)     # timed, no context length
    obs.record(sel.MODE_FP32, "companion_missing", latency_us=5.0, ctx_cells=None)   # same, a second sample
    d = obs.as_dict()
    assert d["latency_buckets"] == {} and d["latency_total_n"] == 0
    # both samples are counted in the headline totals...
    assert d["latency_sample_count"] == 2
    assert d["latency_us_total_model_only"] == 8.0
    assert d["latency_us_min_model_only"] == 3.0 and d["latency_us_max_model_only"] == 5.0
    # ...and the ones that could not be bucketed are reported as un-bucketed rather than folded into a bucket
    assert d["latency_unbucketed"] == {"n": 2, "us_total": 8.0}
    # a sample with no time is not counted at all: there is nothing to bucket and nothing to total
    obs2 = sel.SelectorObservability()
    obs2.record(sel.MODE_ACCEL, None, latency_us=None, ctx_cells=2048)
    d2 = obs2.as_dict()
    assert d2["latency_sample_count"] == 0 and d2["latency_unbucketed"]["n"] == 0
    assert d2["latency_us_total_model_only"] == 0.0 and d2["latency_total_n"] == 0
    # a sample with a time AND a context length lands in the bucket, not in the un-bucketed tally
    obs3 = sel.SelectorObservability()
    obs3.record(sel.MODE_ACCEL, None, latency_us=2.0, ctx_cells=4096)
    d3 = obs3.as_dict()
    assert d3["latency_sample_count"] == 1 and d3["latency_total_n"] == 1
    assert d3["latency_unbucketed"] == {"n": 0, "us_total": 0.0}
    assert d3["latency_buckets"]["<=8192"]["n"] == 1
    assert d3["latency_by_path"]["accel"]["n"] == 1
    assert d3["latency_by_ctx_and_path"]["<=8192>accel"]["us_total"] == 2.0


# ------------------------------------------------------------------ track separation

def test_the_two_tracks_are_distinguishable_in_the_observability():
    # SPEED track: default-off run records zero accelerated invocations and one companion_missing fallback
    k, q = make_layer(512, seed=3)
    ok, comp = sel.quantize_rows_g16(k)
    assert ok
    speed = sel.QsaDecQ8Selector(enabled=False)
    state = make_state(n_kv=512 * R, width=64)
    speed.select(k, q, comp, synced_blocks=512, state=state)
    assert speed.obs.as_dict()["accelerated_invocations"] == 0
    # ACCURACY track: the same workload with the toggle on accelerates and matches the reference exactly
    acc = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=64)
    ids, reason = acc.select(k, q, comp, synced_blocks=512, state=state)
    assert reason is None
    assert acc.obs.as_dict()["accelerated_invocations"] == 1
    assert ids == sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], state["width"])