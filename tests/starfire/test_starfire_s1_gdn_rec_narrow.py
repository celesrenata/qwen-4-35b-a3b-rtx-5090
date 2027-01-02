"""STARFIRE S1 (#55370): the narrow verify window for the GDN recurrent kernel (tools/starfire/gdn_rec_narrow.py).

EVIDENCE CLASS: MODEL, NOT MEASUREMENT. This checks a launch-shape enumeration and an iteration count. It cannot show a
speedup, a numerical change or an SM-contention effect; it shows which bucket a window lands in under each bucketing,
how many staged rows carry no token, and that the flag's bucketing stays inside the instantiations the file already
has. Kernel durations and bit-exactness are GPU questions and are BLOCKED pending authorization (see
results/starfire/manifests/starfire-patches.sha256.json, id S1).

Provenance the tests below pin: upstream sgl-project/sglang PR #55370, merged 1aa4540dc6805eb907f904d16592c15707f98b76;
the local candidate is patches/starfire/basalt-sglang/0001-gdn-rec-narrow-verify-window.patch against engine base
a8c99e072946458da9744423202cb2d3795cefa9. #55370 changes a Triton tile width (BV 32 -> 8); Basalt's value tile is
fixed by its 4-blocks-per-value-head cluster layout, so the local candidate narrows the LAUNCH BUCKET instead, and
these tests record that the two are not the same change.

Run:  pytest tests/starfire/test_starfire_s1_gdn_rec_narrow.py -q     (no GPU, no numpy)
"""
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "starfire"))
import foxfire_env  # noqa: E402,F401
import gdn_rec_narrow as gr  # noqa: E402

PATCH = ROOT / "patches" / "starfire" / "basalt-sglang" / "0001-gdn-rec-narrow-verify-window.patch"


def test_the_pristine_bucketing_is_the_ones_the_engine_has():
    # gdn_window.cu by_rows: <=2 -> <2>, <=4 -> <4>, <=8 -> <8>, else <16>
    assert gr.bucket_of(1, False) == 2
    assert gr.bucket_of(2, False) == 2
    assert gr.bucket_of(3, False) == 4
    assert gr.bucket_of(4, False) == 4
    assert gr.bucket_of(5, False) == 8
    assert gr.bucket_of(8, False) == 8
    assert gr.bucket_of(9, False) == 16
    assert gr.bucket_of(16, False) == 16


def test_the_narrow_bucketing_gives_a_window_its_own_width():
    # the whole point of the flag: no window is rounded up past its own width
    for max_t in range(1, gr.KDEC_MAX_T + 1):
        assert gr.bucket_of(max_t, True) >= max_t, max_t
        # and it is the smallest instantiation that fits, i.e. no dead token beyond what the bucketing forces
        assert gr.dead_tokens(max_t, True) == gr.bucket_of(max_t, True) - max_t


def test_the_narrow_bucketing_never_selects_a_width_smaller_than_the_window():
    # a bucket narrower than the window would drop tokens, which is a correctness failure, not a slowdown
    for max_t in range(1, gr.KDEC_MAX_T + 1):
        assert gr.bucket_of(max_t, True) >= max_t, (max_t, gr.bucket_of(max_t, True))


def test_only_one_window_width_changes_bucket_and_it_is_the_three_token_one():
    # the entire delta of the candidate over the whole domain, as a set difference rather than as prose
    assert gr.changed_widths() == [3]
    assert gr.dead_tokens(3) == 1 and gr.dead_tokens(3, True) == 0
    # every other width lands in the same bucket under both bucketings
    for max_t in range(1, gr.KDEC_MAX_T + 1):
        if max_t != 3:
            assert gr.bucket_of(max_t, False) == gr.bucket_of(max_t, True), max_t


def test_the_shared_memory_row_count_is_unchanged_by_the_bucket():
    # rec_rows(maxt) = maxt <= 8 ? 8 : maxt is the SHARED-MEMORY layout; the bucket moves the loop trip count only.
    # If these ever differed, the candidate would be changing the staged rows and not just the trip count.
    for max_t in range(1, gr.KDEC_MAX_T + 1):
        b, n = gr.bucket_of(max_t, False), gr.bucket_of(max_t, True)
        assert gr.rec_rows(b) == gr.rec_rows(n) == gr.rec_rows(max_t) or max_t > 8, max_t
        assert gr.rec_rows(b) == gr.rec_rows(n), max_t


def test_the_flag_adds_a_trip_count_and_not_a_template():
    # <3> is reached for the first time under the flag: that is the honest statement, and it is what the patch says.
    # rec_block is a template on MAXT and the file already instantiates it at 2, 4, 8 and 16, so no NEW template is
    # added -- but MAXT = 3 is a new trip count, with its own code and its own pressure. Both halves are checked.
    assert gr.new_instantiations() == [3]
    # every width either bucketing reaches is one the file instantiates
    for narrow in (False, True):
        reached = {gr.bucket_of(t, narrow) for t in range(1, gr.KDEC_MAX_T + 1)}
        assert reached <= set(gr.INSTANTIATED), (narrow, reached)


def test_the_domain_is_refused_outside_kdec_max_t():
    # the engine never asks for a wider window; a silent clamp would let a test pass on a domain it does not have
    with pytest.raises(ValueError):
        gr.bucket_of(0, False)
    with pytest.raises(ValueError):
        gr.bucket_of(gr.KDEC_MAX_T + 1, False)
    with pytest.raises(ValueError):
        gr.bucket_of(-1, True)


def test_the_dead_token_count_is_the_iteration_count_the_flag_removes():
    # MAXT is the per-token loop trip count, so staged-minus-real is exactly the iterations removed
    tbl = gr.shape_table()
    assert len(tbl) == gr.KDEC_MAX_T
    removed = sum(r["baseline_dead"] - r["narrow_dead"] for r in tbl)
    assert removed == 1                      # the 3-token window's one dead iteration, and nothing else
    assert [r["max_t"] for r in tbl if r["baseline_dead"] != r["narrow_dead"]] == [3]
    # and no window ever gains a dead token under the flag: narrowing cannot make the trip count worse
    assert all(r["narrow_dead"] <= r["baseline_dead"] for r in tbl)


def test_the_report_is_a_model_and_says_what_it_cannot_show():
    r = gr.report()
    assert r["class"] == "model-not-measurement"
    assert r["timing"] is None
    assert "BLOCKED pending GPU authorization" in r["measured_scope"]
    for word in ("Kernel durations", "decode throughput", "bit-exactness"):
        assert word in r["measured_scope"]
    assert r["toggle"].startswith("--exp gdn_rec_narrow")
    assert "default 0, off" in r["toggle"]
    # upstream's own 24% claim is attributed to upstream and is not reproduced here
    assert "24%" in r["upstream_claim_not_reproduced"]
    assert "upstream's" in r["upstream_claim_not_reproduced"]
    assert r["engine_base"] == "a8c99e072946458da9744423202cb2d3795cefa9"
    assert r["upstream_commit"] == "1aa4540dc6805eb907f904d16592c15707f98b76"


def test_the_provenance_and_the_inapplicability_of_the_upstream_change_are_in_the_module():
    doc = gr.__doc__
    assert "#55370" in doc and "1aa4540dc6805eb907f904d16592c15707f98b76" in doc
    assert "fused_sigmoid_gating_recurrent.py" in doc
    # the finding: upstream narrows a Triton tile width, Basalt's tile is fixed by its cluster layout
    assert "BV" in doc and "RG = 4" in doc and "blockIdx.x / 4" in doc
    # and the engine constants the model is built from
    assert "kDecMaxT" in doc and "gdn_window.hpp:20" in doc
    assert "rec_rows" in doc


def test_the_local_patch_exists_and_is_the_one_the_module_names():
    assert PATCH.is_file(), PATCH
    text = PATCH.read_text()
    assert "src/kernels/cuda/gdn_window.cu" in text
    # the gate, its default, and the flag name
    assert 'basalt::core::exp_flag("gdn_rec_narrow", 0)' in text
    assert "default 0, off" in text
    # the default arm is the pristine bucketing, verbatim: the flag-on branch is an `if` and the original line is the `else` head
    assert "if (gdn_rec_narrow())" in text
    assert "} else if (max_t <= 2) launch(K<2, NJ>::f); else if (max_t <= 4) launch(K<4, NJ>::f); else if (max_t <= 8) launch(K<8, NJ>::f);" in text
    assert "    else launch(K<16, NJ>::f);" in text
    # the flag-on arm really does select the narrow bucket, including the width the pristine bucketing never reached
    assert "else if (max_t <= 3) launch(K<3, NJ>::f);" in text
    # and the module's own claim about the instantiation set is the patch's claim, cited by path
    assert "tools/starfire/gdn_rec_narrow.py" in text
    assert "kDecMaxT is 16" in text


def test_the_patch_is_a_diff_against_the_engine_base_and_not_a_specification():
    # unlike the four candidate specifications in patches/starfire/, these three are applicable diffs
    text = PATCH.read_text()
    assert text.startswith("--- a/src/kernels/cuda/gdn_window.cu\n+++ b/src/kernels/cuda/gdn_window.cu\n")
    assert "@@" in text
    # and it is NOT one of the four specifications: it must not carry their status line
    assert "CANDIDATE SPECIFICATION, NOT AN APPLICABLE DIFF" not in text
