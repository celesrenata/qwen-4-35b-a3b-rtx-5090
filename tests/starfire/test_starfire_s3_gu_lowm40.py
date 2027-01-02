"""STARFIRE S3 (#55373): the NVFP4 low-M gate/up host bound (tools/starfire/gu_lowm40.py).

EVIDENCE CLASS: MODEL, NOT MEASUREMENT. This evaluates a host-side predicate and counts blocks. It cannot show kernel
time, a speedup or a numerical change; it shows which calls the pristine rule and the candidate rule each admit, and
that the block count the rows2 shape chooses is half the multi shape's. Kernel time, decode throughput and
bit-exactness are GPU questions and are BLOCKED pending authorization (see
results/starfire/manifests/starfire-patches.sha256.json, id S3).

Provenance the tests below pin: upstream sgl-project/sglang PR #55373, merged 7e58c036172b09e68fabd20b91ba3fed0d5f4fa0;
the local candidate is patches/starfire/basalt-sglang/0002-gu-lowm40-nvfp4-rows2-one-token.patch against engine base
a8c99e072946458da9744423202cb2d3795cefa9. #55373 adds a NEW 503-line CUDA kernel reading a Marlin-repacked W4A16
expert layout for 2..8 tokens; Basalt has neither that layout nor such a kernel, so the kernel is NOT carried and
these tests record that. What is carried is the host bound, and the row bound differs too.

Run:  pytest tests/starfire/test_starfire_s3_gu_lowm40.py -q     (no GPU, no numpy)
"""
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "starfire"))
import foxfire_env  # noqa: E402,F401
import gu_lowm40 as gu  # noqa: E402

PATCH = ROOT / "patches" / "starfire" / "basalt-sglang" / "0002-gu-lowm40-nvfp4-rows2-one-token.patch"


def test_the_pristine_rule_is_the_one_the_engine_has():
    # iq_kernels.cu's GU_CASE macro: `gu_rows2_on() && cap_entries <= 16`
    assert gu.GU_ROWS2_BOUND == 16
    assert gu.gu_rows2_eligible(True, 1)
    assert gu.gu_rows2_eligible(True, 16)
    assert not gu.gu_rows2_eligible(True, 17)
    # and the gate being off admits nothing, whatever the count
    assert not gu.gu_rows2_eligible(False, 1)
    assert not gu.gu_rows2_eligible(False, 10 ** 6)


def test_the_candidate_rule_is_exactly_one_entry_and_is_off_by_default():
    assert gu.GU_LOWM40_BOUND == 1
    assert gu.GU_LOWM40_BOUND < gu.GU_ROWS2_BOUND    # tighter than the pristine bound, on the same quantity
    assert gu.lowm40_eligible(True, 1)
    assert not gu.lowm40_eligible(True, 2)
    assert not gu.lowm40_eligible(False, 1)          # the gate off admits nothing: default-off
    assert not gu.lowm40_eligible(False, 0)
    assert gu.lowm40_eligible(True, 1, bound=4)      # the bound is a parameter, not a magic 1
    assert not gu.lowm40_eligible(True, 5, bound=4)


def test_the_patched_condition_is_a_disjunction_whose_second_arm_is_a_subset_of_the_first():
    # the patch REPLACES the condition line with `(rows2 || gu_lowm40_eligible(cap)) && L.n_ff % 2 == 0`.
    # Both bounds are on the same quantity (the call's total entry count) and the candidate's is tighter, so the
    # second arm admits a strict SUBSET of the first: the condition never takes a call the pristine rule refused.
    for cap in range(0, 40):
        old = gu.gu_rows2_eligible(True, cap)
        new = gu.rows2_taken(True, True, cap)
        assert new == old, cap               # the candidate's arm never changes any call's outcome
        assert gu.lowm40_eligible(True, cap) <= old, cap   # subset, never a widening
    # with the candidate's gate off the condition reduces to the pristine one, and with both gates off nothing launches
    for cap in range(0, 40):
        assert gu.rows2_taken(True, False, cap) == gu.gu_rows2_eligible(True, cap), cap
        # both gates off: nothing launches. (At cap 0 the candidate's `<= 1` bound is true on its own, which is why
        # the guard here is on BOTH gates being off rather than on the candidate's gate alone.)
        assert gu.rows2_taken(False, False, cap) is False
        if cap > 1:
            assert gu.rows2_taken(False, True, cap) is False
    # the subset relation is exhaustive, not a spot check: enumerate every cap this branch can ever see
    caps = range(0, 257)
    assert all(gu.lowm40_eligible(True, c) <= gu.gu_rows2_eligible(True, c) for c in caps)
    assert all(gu.rows2_taken(True, True, c) == gu.gu_rows2_eligible(True, c) for c in caps)
    assert all(gu.rows2_taken(True, False, c) == gu.rows2_taken(True, True, c) for c in caps)
    assert any(gu.lowm40_eligible(True, c) and not gu.lowm40_eligible(True, c + 1) for c in caps)


def test_a_one_token_window_already_qualified_under_the_pristine_rule():
    # the honest finding: the candidate's lead example is NOT a case it changes. A one-token verify window routes one
    # entry per group, so cap_entries is small and the pristine bound of 16 already admits it.
    r = gu.report()["one_token_window"]
    assert r["cap_entries"] == 1
    assert r["rows2_under_pristine_rule"] is True
    assert r["rows2_under_candidate_rule"] is True
    assert "adds nothing here" in r["note"]
    # and the many-groups-at-one-token case too, at the counts a single token actually produces
    m = gu.report()["many_groups_one_token"]
    assert m["rows2_under_pristine_rule"] is True
    assert m["rows2_under_candidate_rule"] is True


def test_what_the_candidate_actually_adds_is_narrower_coverage_and_that_is_stated():
    # both bounds are on the call's TOTAL, the candidate's is tighter, so the candidate adds no call the pristine
    # rule refused. The report must say that rather than present it as a coverage gain.
    r = gu.report()["what_the_candidate_actually_adds"]
    ex = r["example"]
    assert ex["cap_entries"] == 1 and ex["n_groups"] == 1
    assert ex["rows2_under_pristine_rule"] is True
    assert ex["rows2_under_candidate_rule"] is True
    assert "strict SUBSET" in r["why"]
    assert "which bound decides" in r["honesty"]
    assert "the whole delta" in r["honesty"]
    # the counterexample: 24 entries over 24 groups IS every-group-one-row, yet both rules refuse it, because the
    # candidate's bound is on the total and not per group. A per-group widening would be a different, larger change.
    ce = r["counterexample_that_is_NOT_added"]
    assert ce["cap_entries"] == 24 and ce["n_groups"] == 24
    assert ce["spread"]["possible"] is True                  # the shape fits
    assert ce["rows2_under_pristine_rule"] is False          # 24 > 16: refused today
    assert ce["rows2_under_candidate_rule"] is False         # 24 > 1: refused by the candidate too
    assert "NOT what this patch does" in ce["note"]


def test_group_spread_uses_the_pigeonhole_and_reports_the_true_ceiling():
    # a group's range is a subset of the call's entries, so every-group-one-row needs at most one entry per group
    assert gu.group_spread(1, 8)["possible"] is True
    assert gu.group_spread(8, 8)["possible"] is True
    assert gu.group_spread(8, 7)["possible"] is False       # 8 entries over 7 groups forces a group of 2
    assert gu.group_spread(24, 24)["possible"] is True
    assert gu.group_spread(24, 8)["possible"] is False
    # the ceiling is reported whether or not the shape is possible: it is how far a call is from the shape
    assert gu.group_spread(24, 8)["ceiling_per_group"] == 3
    assert gu.group_spread(8, 7)["ceiling_per_group"] == 2
    assert gu.group_spread(1, 8)["ceiling_per_group"] == 1
    assert gu.group_spread(24, 24)["ceiling_per_group"] == 1
    # a call with no groups is refused rather than reported as possible
    assert gu.group_spread(0, 0)["possible"] is False
    assert "no groups" in gu.group_spread(0, 0)["reason"]
    assert gu.group_spread(0, 0)["ceiling_per_group"] is None
    # the ceiling is a genuine ceiling: no grouping of cap over groups beats it
    for cap in range(0, 40):
        for groups in range(1, 12):
            s = gu.group_spread(cap, groups)
            assert -(-cap // groups) == s["ceiling_per_group"]
            assert s["possible"] == (cap <= groups)


def test_the_rows2_grid_is_half_the_multi_grid_and_an_odd_n_ff_is_refused():
    # GU_ROWS = 8 rows a block, one warp each: rows2 covers 2*n_ff rows in n_ff/8 blocks, the multi kernel in 2*n_ff/8
    n_ff = 512
    assert gu.GU_ROWS == 8
    assert gu.blocks(1, n_ff, True) == n_ff // 8 == 64
    assert gu.blocks(1, n_ff, False) == 2 * n_ff == 1024
    assert gu.blocks(1, n_ff, False) / gu.blocks(1, n_ff, True) == 16.0
    # the branch guards on `L.n_ff % 2 == 0`; an odd width is not a launch shape at all
    with pytest.raises(ValueError):
        gu.blocks(1, 511, True)
    with pytest.raises(ValueError):
        gu.blocks(1, 511, False)


def test_the_report_is_a_model_and_says_what_it_cannot_show():
    r = gu.report()
    assert r["class"] == "model-not-measurement"
    assert r["timing"] is None
    assert "BLOCKED pending GPU authorization" in r["measured_scope"]
    for word in ("Kernel time", "decode throughput", "bit-exactness"):
        assert word in r["measured_scope"]
    # the Marlin-repacked weights are absent, which is why the NVFP4 path cannot be exercised here at all
    assert "Marlin-repacked NVFP4 weights are absent" in r["measured_scope"]
    assert r["toggle"].startswith("--exp gu_lowm40")
    assert "default 0, off" in r["toggle"]
    assert r["gguf_type"] == 40 and r["n_embd"] == 2048
    assert r["engine_base"] == "a8c99e072946458da9744423202cb2d3795cefa9"
    assert r["upstream_commit"] == "7e58c036172b09e68fabd20b91ba3fed0d5f4fa0"


def test_the_upstream_kernel_is_recorded_as_not_carried_and_the_row_bounds_differ():
    r = gu.report()
    # #55373 adds a new kernel and takes 2..8 rows; this candidate adds a bound and takes exactly 1
    assert "NOT carried" in r["upstream_not_carried"]
    assert "503-line" in r["upstream_not_carried"]
    assert "Marlin" in r["upstream_not_carried"]
    assert "2..8" in r["upstream_not_carried"]
    assert "exactly 1" in r["upstream_not_carried"]
    doc = gu.__doc__
    assert "#55373" in doc and "7e58c036172b09e68fabd20b91ba3fed0d5f4fa0" in doc
    assert "_sm120_qwen_request_rows" in doc            # the rename #55373 does in unquant.py
    assert "native_gu_rows2_kernel" in doc              # the Basalt kernel the bound actually gates
    assert "(e1 - e0 == 1)" in doc                     # why a loosened bound can only be slower, never wrong


def test_the_local_patch_exists_and_is_the_one_the_module_names():
    assert PATCH.is_file(), PATCH
    text = PATCH.read_text()
    assert "src/kernels/cuda/iq_kernels.cu" in text
    assert 'basalt::core::exp_flag("gu_lowm40", 0)' in text
    assert "default 0, off" in text
    # the branch condition is widened, not replaced: both arms are in the new line
    assert "if ((rows2 || gu_lowm40_eligible(cap_entries)) && L.n_ff % 2 == 0) {" in text
    # the original condition line is gone, so no second `if` is nested behind the new one
    assert "-            if (rows2 && L.n_ff % 2 == 0) {" in text
    # the new parameter is trailing and defaulted, so no other caller changes
    assert "int64_t cap_entries = 0) {" in text
    assert "cap_entries <= 16, cap_entries); break;" in text
    # the NVFP4 branch it sits inside is the type-40, n_embd-2048 one
    assert "if constexpr (TG == 40)" in text
    assert "L.n_embd == 2048" in text
