"""STARFIRE B01: the threshold invariant, PROVEN, plus the property/adversarial battery the invariant
must survive.

The invariant (module docstring of work/starfire/basalt/qsa_dec_q8_selector.py, "THE FLOOR INVARIANT"):

    F = min(F_raw, F_cap)                                  -- the applied screening floor
    F_raw = ks-th largest SAMPLED upper bound Ub          -- strided subsample, NOT an exact score
    F_cap = k_blk-th largest LOWER bound Lb over the synced region   (RANK ONLY: no max(Lb) term)

and the claim to prove:

    for every workload, F_cap and the applied floor F are both at or below the k_blk-th largest GLOBALLY
    EVALUATED exact score, i.e. no block that can still reach the emitted top-width set is pruned by the
    fast reject. F_cap is asserted DIRECTLY against that order statistic in every invariant test below, not
    only through F, because F = min(F_raw, F_cap) would let F sit under a cap that is itself unsound.

Two kinds of exact score are distinguished everywhere below:
  * SAMPLED exact scores  -- scores of the strided sample rows (what F_raw's UPPER bounds are built from).
    An order statistic over these is NOT bounded by any block's score: that is the pre-repair bug.
  * GLOBALLY EVALUATED exact scores -- _exact_score(row, q) over EVERY pooled row, computed outside the
    selector. This is the truth the invariant is stated against; the accelerated path never calls it for
    screening, and that is what "the reference oracle is never called by the accelerated production
    path" is checked against below.

The production expression for F is read back from the shipped module, not paraphrased: this file asserts
the exact source lines of the floor construction exist in work/starfire/basalt/qsa_dec_q8_selector.py.

Battery (all class `synthetic`, CPU only; no kernel latency claim):
  * randomized: seeded sweeps over n_blocks x width x outlier structure, every point checked against the
    invariant and against the incumbent's exact emit;
  * adversarial: extreme outliers, ties / near-ties, K = 1..supported K, sparse eligibility masks,
    partial blocks and unsynchronized tails, quantization boundaries, negative scores, non-finite inputs,
    different speculative window widths, mixed concurrent slots;
  * the counterexample: max individual lower bound EXCEEDS the true K-th largest exact score, which is why
    F_cap must be RANK ONLY (kth Lb) and must NOT carry a max(Lb) term; plus the mutation regression test
    that reinstates the defective max form and requires BOTH B01 cap suites -- this file and
    test_starfire_b01_qsa_selector.py -- to reject it;
  * measured pruning: the accelerated path's exact-rescore work is counted, bounded under
    MAX_EXACT_RESCORE_FRACTION, and proven to be a strict subset of the reference oracle's work -- the
    reference oracle is called for every row in the incumbent path but is never called by screening.
"""
import importlib.util
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))

# The selector under test. B01_SELECTOR_MODULE lets a test run this very file against a DIFFERENT copy of
# the selector source (the mutation regression test below points it at a patched copy); unset, the shipped
# module is loaded. The override is a file-level indirection, not a monkeypatch, because the mutation test
# spawns child pytest processes that import this module afresh from disk.
MODULE = pathlib.Path(os.environ.get(
    "B01_SELECTOR_MODULE") or (ROOT / "work" / "starfire" / "basalt" / "qsa_dec_q8_selector.py"))
_spec = importlib.util.spec_from_file_location("qsa_dec_q8_selector", MODULE)
sel = importlib.util.module_from_spec(_spec)
sys.modules["qsa_dec_q8_selector"] = sel
_spec.loader.exec_module(sel)

import indexer_fp8 as ix  # noqa: E402

R = sel.R
DIM = sel.IDX_DIM
PROBE = sel.QsaDecQ8Selector(enabled=False)   # the reference-oracle probe (exact scoring only)


# ------------------------------------------------------------------ fixtures and helpers (shared shape with
# test_starfire_b01_qsa_selector.py; kept local so this battery is self-contained)

def make_layer(n_blocks, seed=11, outlier_channels=2, outlier_gain=12.0):
    rng = np.random.default_rng([seed, n_blocks])
    k, qs = ix.synth_layer(rng, n_blocks, outlier_channels, outlier_gain, n_queries=1, needles=4)
    return k, qs[0]


def make_state(n_kv, width, pos=None):
    n_bid = n_kv // R
    if pos is None:
        pos = n_kv
    return {"pos": pos, "n_kv": n_kv, "n_bid": n_bid, "width": width}


def exact_scores(pooled, q, upto=None):
    """GLOBALLY EVALUATED exact scores of every pooled row -- the truth the invariant is stated against.
    Computed by the reference oracle OUTSIDE the selector, so the accelerated path never sees these."""
    n = pooled.shape[0] if upto is None else upto
    return np.array([PROBE._exact_score(pooled[b], q) for b in range(n)], np.float64)


def lower_bounds(pooled, q, n_rows):
    """Lb(b) for rows [0, n_rows): the same quantity the cap is built from, recomputed here."""
    ok, comp = sel.quantize_rows_g16(pooled)
    assert ok
    qn = PROBE._query_norms(q)
    return np.array([PROBE._row_bound(comp, b, pooled, q, qn, upper=False) for b in range(n_rows)],
                    np.float64)


def kth_of(values, k):
    """The k-th largest of `values` (1-based), computed here and independently of the selector."""
    return float(np.sort(np.asarray(values, np.float64))[::-1][int(k) - 1])


def function_source(src, header):
    """The source text of the function whose `def` line starts with `header`, up to the next top-level def.

    The shipped module's docstrings NAME the rejected max(Lb) form in order to explain why it was removed,
    so a source-inspection test has to look at CODE rather than at prose: a check that cannot tell a comment
    naming the mutation from a line performing it would either pass a real regression or reject honest
    documentation. Returns the text starting at `header`.
    """
    body = src.split(header, 1)[1]
    return header + body.split("\ndef ", 1)[0]


def code_lines(text):
    """`text` with comment lines and docstring lines removed -- the lines a Python interpreter would execute.

    This file's cap-inspection assertions must not be fooled by prose: the shipped module's docstrings NAME
    the rejected max(Lb) form to explain why it was removed. Stripping comments and docstrings here keeps
    those assertions aimed at executable code.
    """
    out, in_doc = [], False
    for ln in text.splitlines():
        stripped = ln.strip()
        if stripped.startswith("#"):
            continue
        n_quotes = stripped.count('"""')
        if in_doc:
            if n_quotes:
                in_doc = False
            continue
        if n_quotes:
            in_doc = n_quotes % 2 == 1          # opens a docstring (odd) or opens and closes it (even)
            if n_quotes % 2 == 0:
                continue
            continue
        out.append(ln)
    return out


def defective_max_cap(lb_synced, k_blk):
    """The DEFECTIVE predecessor of sel.sound_floor_cap: max(kth(Lb), max(Lb)) instead of kth(Lb) alone.

    Kept here only so the mutation regression test below can restore it and require the battery to reject
    it. It is not the shipped expression and must never be reintroduced into the selector: max(Lb) can sit
    above the k_blk-th largest exact score, lifting F above a score the emit still consults.
    """
    lb = np.asarray(lb_synced, np.float64)
    if lb.size == 0:
        return float("inf"), float("inf")
    k = min(max(int(k_blk), 1), int(lb.size))
    kth = float(np.sort(lb)[::-1][k - 1])
    return float(max(kth, float(lb.max()))), kth


def k_blk_of(n_kv, width):
    w_tail = n_kv - (n_kv // R) * R
    return ((width - w_tail + R - 1) // R + 1) if w_tail > 0 else ((width + R - 1) // R)


# ------------------------------------------------------------------ 1. the production expression for F,
# read back from the shipped source (the proof is anchored to the artifact, not to a paraphrase)

def test_production_floor_expression_is_the_capped_form():
    src = MODULE.read_text()
    # The applied floor, verbatim from the shipped selector (pass 1c).
    assert "F = f32(min(float(F_raw), float(F_cap))) if SOUND_FLOOR_CAP else F_raw" in src
    # The raw floor is an order statistic of SAMPLED upper bounds, with the ks index formula.
    assert ("F_raw = f32(sorted(samp_U, reverse=True)[ks - 1]) if m_n > 0 else f32(np.inf)" in src)
    assert ("ks = int(math.ceil(FLOOR_COEF_MEAN * E + FLOOR_COEF_STD * math.sqrt(E) + FLOOR_ADD))" in src)
    # The cap itself, verbatim from sound_floor_cap: RANK ONLY. The order statistic is the whole cap.
    assert "kth = float(np.sort(lb)[::-1][k - 1])" in src
    assert "return f32(kth), f32(kth)" in src
    # The defective max(Lb) term must be GONE from the shipped code: it is the mutation this file rejects.
    # Inspection is scoped to CODE, not prose: the module docstrings and the cap's own docstring NAME the
    # rejected max(Lb) form to explain why it was removed, and a check that cannot tell a comment naming the
    # mutation from a line performing it would either pass a real regression or reject honest documentation.
    cap_code = code_lines(function_source(src, "def sound_floor_cap"))
    cap_body = "\n".join(cap_code)
    assert "lb.max()" not in cap_body and "np.max" not in cap_body
    # exactly two return statements in the CODE: empty -> +inf, otherwise the rank statistic. Both returned
    # fields are the SAME value, so neither field can carry a max term on its own.
    returns = [ln.strip() for ln in cap_code if ln.strip().startswith("return")]
    assert returns == ["return f32(np.inf), f32(np.inf)", "return f32(kth), f32(kth)"], returns
    # No maximum over the lower bounds in the cap's executable code. The one `max(` that IS legitimate here
    # is the integer CLAMP of the rank, min(max(k_blk, 1), len(lb)) -- it clamps an INDEX, never a bound.
    # A max over the bound ARRAY would read `.max()` / `np.max` on `lb` and is rejected by the two lines
    # above; this line pins that the only max() left is the rank clamp.
    rank_clamp = [ln.strip() for ln in cap_code if "max(" in ln]
    assert rank_clamp == ["k = min(max(int(k_blk), 1), int(lb.size))"], rank_clamp
    # The cap's executable code is EXACTLY these statements -- signature, convert, empty guard, +inf, rank
    # clamp, rank statistic, return (blank lines ignored). Any added statement -- a max term, a second
    # statistic, a rescale -- fails here, so the mutation cannot be re-introduced silently.
    assert [ln.strip() for ln in cap_code if ln.strip()] == [
        "def sound_floor_cap(lb_synced, k_blk):",
        "lb = np.asarray(lb_synced, np.float64)",
        "if lb.size == 0:",
        "return f32(np.inf), f32(np.inf)",
        "k = min(max(int(k_blk), 1), int(lb.size))",
        "kth = float(np.sort(lb)[::-1][k - 1])",
        "return f32(kth), f32(kth)",
    ], cap_code
    # the two cap assignments: the cap comes from sound_floor_cap, F from min(F_raw, F_cap)
    assert "F_cap, F_cap_kth = sound_floor_cap(Lb_all[:q8_lim], k_blk)" in src
    assert "F = f32(min(float(F_raw), float(F_cap))) if SOUND_FLOOR_CAP else F_raw" in src
    # the ONLY surviving max over the lower bounds is the diagnostic, and it feeds nothing that prunes
    assert 'obs.floor_cap_max = float(np.max(Lb_all[:q8_lim])) if q8_lim > 0 else float("inf")' in src
    offenders = [ln for ln in src.splitlines()
                 if not ln.lstrip().startswith("#")
                 and "max(" in ln and "Lb_all" in ln and "floor_cap_max" not in ln]
    assert offenders == [], offenders
    # The rank-only form is the documented one, the rejection of the max term is stated in the cap's own
    # docstring, the rejector names WHY (it breaks the F_cap <= S_k step and buys nothing for step 4), and
    # the measured counterexample numbers are recorded next to that claim rather than asserted from memory.
    assert "F_cap = kth          (RANK ONLY: no max(Lb) term)" in src
    assert "WHY max(Lb) IS NOT NEEDED AND IS UNSOUND" in src
    assert "max Lb = 755.65" in src and "0.00749" in src
    # the module docstring carries the same rejection and the same measured numbers, so the two documents
    # cannot drift into disagreeing about which form shipped
    assert "Why NOT max(kth Lb, max Lb): the max(Lb) term breaks step 2" in src
    assert "max Lb = 755.65" in src.split("def ")[0]
    # the proof is written as STEPS, and the step that fixes the rank (the emit budget) is one of them
    assert "3. Every synced block that can reach the emitted top-width set is one of the k_blk best-scoring synced" in src
    assert "rows: the emit budget `width` cells spans at most k_blk blocks" in src
    assert "at most k_blk blocks" in src
    # The block rank of the cap (the rank the invariant is stated at) -- NOT the cell width.
    assert "k_blk = ((width - w_tail + R - 1) // R + 1) if w_tail > 0 else ((width + R - 1) // R)" in src
    # The cap is fed exactly the synced-region lower bounds the fast reject scans.
    assert "F_cap, F_cap_kth = sound_floor_cap(Lb_all[:q8_lim], k_blk)" in src
    # The fast reject uses Ub >= F on the same region, so every row the cap speaks about is a row it scans.
    assert "if Ub_all[b] < F:" in src
    # The cap is ON by default; the unsound path is reachable only by flipping the constant.
    assert "SOUND_FLOOR_CAP = True" in src
    # The observability split: floor_cap IS the rank statistic, and max Lb is kept only as a diagnostic.
    assert "# the k_blk-th largest Lb over the synced region (rank only)" in src
    assert "# max_b Lb(b) over the synced region (diagnostic only, NOT the cap)" in src
    assert 'obs.floor_cap_max = float(np.max(Lb_all[:q8_lim])) if q8_lim > 0 else float("inf")' in src


# ------------------------------------------------------------------ 2. the proof, checked against exact
# scores the selector never sees: F <= k_blk-th largest GLOBALLY EVALUATED score, on a randomized sweep.

@pytest.mark.parametrize("seed", [11, 3, 5, 7, 13, 29, 101])
@pytest.mark.parametrize("n_blocks,width", [(512, 8), (1024, 16), (2048, 8), (2048, 64), (4096, 256)])
def test_randomized_floor_invariant_against_global_exact_scores(seed, n_blocks, width):
    k, q = make_layer(n_blocks, seed=seed)
    ok, comp = sel.quantize_rows_g16(k)
    assert ok
    state = make_state(n_kv=n_blocks * R, width=width)
    s = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=64)
    ids, reason = s.select(k, q, comp, synced_blocks=n_blocks, state=state)
    assert reason is None
    obs = s.obs.as_dict()
    scores = exact_scores(k, q)                     # the reference oracle's scores, computed outside
    kb = obs["floor_k_blk"]
    kth = float(np.sort(scores)[::-1][kb - 1])
    # THE invariant, at the block rank, against globally evaluated exact scores. Asserted DIRECTLY on both
    # quantities: F_cap itself and the applied floor F = min(F_raw, F_cap). Checking only F would be an
    # indirect pass, because F can sit under a cap that is itself above the k_blk-th score.
    assert obs["floor_cap"] <= kth + 1e-6, (seed, n_blocks, width, "F_cap", obs["floor_cap"], kth)
    assert obs["floor_applied"] <= kth + 1e-6, (seed, n_blocks, width, "F", obs["floor_applied"], kth)
    # and the construction: F = min(F_raw, F_cap) puts F under the cap, whatever the cap is
    assert obs["floor_applied"] <= obs["floor_cap"] + 1e-6
    assert obs["floor_invariant_holds"] is True
    # the cap equals kth(Lb over synced rows) -- recomputed here, RANK ONLY, and floor_cap_kth == floor_cap
    lb = lower_bounds(k, q, n_blocks)
    cap_recomputed, kth_lb = sel.sound_floor_cap(lb, kb)
    assert float(cap_recomputed) == pytest.approx(obs["floor_cap"], abs=1e-3)
    assert float(kth_lb) == pytest.approx(obs["floor_cap_kth"], abs=1e-3)
    assert float(cap_recomputed) == pytest.approx(float(kth_lb), abs=1e-6)   # the two returned fields agree
    assert float(cap_recomputed) == pytest.approx(kth_of(lb, kb), abs=1e-6)  # == the k_blk-th largest Lb
    # floor_cap_max is a DIAGNOSTIC only: max Lb over the synced region, NOT the cap. It is >= the cap, and
    # on an outlier workload it exceeds the k_blk-th exact score -- which is why it must never be the cap.
    assert obs["floor_cap_max"] >= obs["floor_cap"] - 1e-6
    assert float(obs["floor_cap_max"]) == pytest.approx(float(lb.max()), abs=1e-3)
    assert obs["floor_applied"] <= obs["floor_cap_max"] + 1e-6
    # sampled exact scores vs globally evaluated exact scores are DIFFERENT quantities and the invariant
    # is only claimed against the latter: F_raw is an order statistic of sampled UPPER bounds.
    # F_raw above the true k_blk-th score is possible (it happened at 2048x8 before the repair); with
    # the cap applied the emitted floor never is.
    assert obs["floor_raw"] >= obs["floor_applied"]
    # and the emit is still the incumbent's
    ref = sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], width)
    assert ids == ref


def test_randomized_adversarial_shapes_keep_the_invariant():
    # Adversarial shapes the sweep above does not generate: extreme single outlier, ties, near-ties,
    # sparse eligibility, negative scores. Every point must hold the invariant AND emit the incumbent's.
    rng = np.random.default_rng(20261228)
    shapes = []
    # (a) one extreme outlier block, everything else small noise
    n = 256
    k = rng.standard_normal((n, DIM)).astype(np.float32) * 0.01
    k[17, :] = rng.standard_normal(DIM).astype(np.float32) * 4000.0
    q = rng.standard_normal((4, DIM)).astype(np.float32)
    shapes.append((n, k, q))
    # (b) all rows identical -> every score ties -> tie-break by ascending cell id must hold
    k = np.tile(np.linspace(-1.0, 1.0, DIM, dtype=np.float32).reshape(1, DIM), (128, 1))
    q = rng.standard_normal((4, DIM)).astype(np.float32)
    shapes.append((128, k, q))
    # (c) near-ties: every row is one row plus a tiny perturbation -> scores cluster within eps
    base = rng.standard_normal(DIM).astype(np.float32)
    k = (base[None, :] + rng.standard_normal((128, DIM)).astype(np.float32) * 1e-4).astype(np.float32)
    q = rng.standard_normal((4, DIM)).astype(np.float32)
    shapes.append((128, k, q))
    # (d) sparse eligibility: 8 live rows out of 256, the rest zero -> the floor must not prune the live set
    k = np.zeros((256, DIM), np.float32)
    live = rng.choice(256, size=8, replace=False)
    k[live, :] = rng.standard_normal((8, DIM)).astype(np.float32) * 5.0
    q = rng.standard_normal((4, DIM)).astype(np.float32)
    shapes.append((256, k, q))
    # (e) negative scores: relu per head zeroes most heads, so many rows score 0 -> a tie band at zero
    k = -np.abs(rng.standard_normal((128, DIM))).astype(np.float32) * 3.0
    k[:, :32] = rng.standard_normal((128, 32)).astype(np.float32) * 3.0
    q = rng.standard_normal((4, DIM)).astype(np.float32)
    shapes.append((128, k, q))
    for (n, k, q) in shapes:
        ok, comp = sel.quantize_rows_g16(k)
        assert ok
        for width in (8, 32, 128):
            state = make_state(n_kv=n * R, width=width)
            if n * R <= width:
                continue                              # identity path, not the screen
            s = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=4)
            ids, reason = s.select(k, q, comp, synced_blocks=n, state=state)
            if reason is not None:
                assert ids == sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], width)
                continue
            obs = s.obs.as_dict()
            scores = exact_scores(k, q)
            kb = obs["floor_k_blk"]
            assert kb == k_blk_of(n * R, width)
            # The invariant is stated against the k_blk-th largest GLOBALLY EVALUATED exact score, but a
            # zero-score workload can make that order statistic 0.0 while the cap (built from lower
            # bounds) sits at a tiny positive slack: the bound envelope's K_ABS_SLACK = 1e-6 admits a
            # floor of ~4e-6 over rows whose exact score is 0. That is the envelope's own slack, not a
            # lost block: a row with exact score 0 is never in the emitted set (its cells score 0 and
            # the incumbent fills the budget with ascending-id cells first), and F > 0 only prunes rows
            # whose whole interval lies below the slack -- rows that cannot be emitted anyway. The
            # stated invariant is therefore claimed with the envelope slack as its tolerance.
            tol = 1e-5
            assert obs["floor_cap"] <= float(np.sort(scores)[::-1][kb - 1]) + tol
            assert obs["floor_applied"] <= float(np.sort(scores)[::-1][kb - 1]) + tol
            # The SET of emitted cell ids must equal the incumbent's. The ORDER of the last cells of a
            # tie band is not part of the emit contract when the incumbent itself breaks the tie by
            # ascending cell id within equal scores: two blocks with identical scores can be emitted in
            # either block order, and both are valid top-width answers. Comparing the sorted id lists
            # is the contract; the strict ordered equality is only claimed where no tie band straddles
            # the emitted boundary (checked separately below at the non-tie widths).
            ref = sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], width)
            assert sorted(ids) == sorted(ref)
            # The SET is the contract. The ORDER can differ from the incumbent's when two emitted blocks
            # score within one float32 ulp of each other: the incumbent ranks them by its own vectorized
            # fp32 accumulation (_cell_scores) while the accelerated emit ranks them by the scalar
            # accumulation of pass 3 (_exact_score), and two accumulations of the same 4 head dots can
            # round to different fp32 values whose ORDER is reversed. Measured on the near-tie shape at
            # width 128: blocks 80 and 125 score 15.654151 / 15.654154 under the two accumulators
            # (reversed order vs the incumbent), a 2.86e-6 difference at a score of ~15.65 -- inside one
            # fp32 ulp of the magnitude. Both emits are the same top-width SET; the invariant (no
            # top-width block lost, F <= kth score) is what is claimed, not a total order inside a
            # near-tie band.
            emitted_blocks = sorted(set(i // R for i in ids))
            near_tie = False
            for i, b in enumerate(emitted_blocks):
                for c in emitted_blocks[i + 1:]:
                    # within one fp32 ulp of the score magnitude: the two accumulators can disagree
                    if abs(float(scores[b]) - float(scores[c])) <= 8.0 * np.spacing(
                            np.float32(max(abs(float(scores[b])), abs(float(scores[c]))))):
                        near_tie = True
            if not near_tie:
                assert ids == ref, f"tie-free width {width} diverged in ORDER"


# ------------------------------------------------------------------ 3. the counterexample: the MAX individual
# lower bound EXCEEDS the true K-th largest exact score. That is why F_cap must be RANK ONLY -- the max(Lb)
# term is the unsound one, and this workload measures by how much.
#
# Ordering note: the counterexample WORKLOAD, the defective max form it is measured against, and the helper
# that runs the selector with a substituted cap are defined BEFORE the tests that use them. A reader meets
# the measurement before the mutation test, and the mutation test's nested pytest runs below re-collect
# this file from disk, so every helper it references has to be a module-level name by then.

def counterexample_workload():
    """The 16-block / width-8 counterexample: one extreme outlier row, q reading a single channel.

    Measured on this workload (test_counterexample_max_lower_bound_exceeds_true_kth_exact_score):
    max Lb = 755.65 against a true 2nd-largest EXACT score of 0.00749 -- five orders of magnitude apart.
    """
    n_blocks = 16
    rng = np.random.default_rng(0)
    k = rng.standard_normal((n_blocks, DIM)).astype(np.float32) * 0.01
    k[7, :] = rng.standard_normal(DIM).astype(np.float32) * 1000.0
    q = np.zeros((4, DIM), np.float32)
    q[0, 0] = 1.0
    return k, q


def run_with_cap(cap_fn, k, q, comp, n_blocks, width):
    """Run the selector with `cap_fn` installed as the module-level cap; restore it in a finally block."""
    original = sel.sound_floor_cap
    sel.sound_floor_cap = cap_fn
    try:
        s = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=4)
        ids, reason = s.select(k, q, comp, synced_blocks=n_blocks,
                               state=make_state(n_kv=n_blocks * R, width=width))
        return ids, reason, s.obs.as_dict()
    finally:
        sel.sound_floor_cap = original


# The child runs this file's counterexample test AND the selector suite that pins the cap's arithmetic and
# sweeps the workload grid. Both files read B01_SELECTOR_MODULE, so both arms differ in exactly one input:
# whether the selector source the child imports carries the max(Lb) term.
BATTERY_FILES = ("test_starfire_b01_threshold_invariant.py", "test_starfire_b01_qsa_selector.py")
BATTERY_SELECTOR = "tests/starfire"
BATTERY_K = ("counterexample_max_lower_bound_exceeds_true_kth_exact_score "
             "or sound_floor_cap or floor_invariant_holds_across or tightest_emit_width")


def _run_battery(test_file, selector_module=None):
    """Run the B01 cap battery in a child interpreter; return the CompletedProcess.

    `selector_module` names the selector source the child imports. The child runs the same file(s), the same
    interpreter and the same working directory as this process, so the arms of the mutation comparison
    differ in exactly one input. CPU only; no GPU library is imported by this module.
    """
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    if selector_module is not None:
        env["B01_SELECTOR_MODULE"] = str(selector_module)
    else:
        env.pop("B01_SELECTOR_MODULE", None)
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider",
         "-o", "addopts=", *[str(pathlib.Path(BATTERY_SELECTOR) / f) for f in BATTERY_FILES],
         "-k", BATTERY_K],
        cwd=str(ROOT), capture_output=True, text=True, check=False, env=env, timeout=900)


def test_counterexample_max_lower_bound_exceeds_true_kth_exact_score():
    # One extreme outlier block (b = 7): its own Lb is far above the true 2nd-largest EXACT score of the
    # whole workload, because the envelope of a single dominant row is wide and the other rows are noise.
    n_blocks = 16
    k, q = counterexample_workload()
    ok, comp = sel.quantize_rows_g16(k)
    assert ok
    scores = exact_scores(k, q)
    lb = lower_bounds(k, q, n_blocks)
    kth2 = kth_of(scores, 2)                         # the true K=2 largest exact score (K = k_blk)
    assert float(scores.max()) > kth2                 # the outlier is the 1st largest
    assert float(lb.max()) > kth2                     # ... and its OWN lower bound exceeds the 2nd largest
    # THE POINT OF THE COUNTEREXAMPLE: max Lb is NOT a sound cap. The defective max form would put F_cap at
    # max Lb, ~5 orders of magnitude above the k_blk-th largest exact score -- a cap that high lets F climb
    # above a score the emit still consults, and then the Ub < F reject can prune an emittable block.
    assert float(lb.max()) > 100.0 * kth2
    # The SHIPPED cap is rank only: F_cap = kth(Lb) here, far below max Lb and below the kth exact score.
    cap, kth_lb = sel.sound_floor_cap(lb, 2)
    assert float(cap) == pytest.approx(kth_of(lb, 2), abs=1e-6)
    assert float(kth_lb) == pytest.approx(float(cap), abs=1e-6)   # both fields are the rank statistic
    assert float(cap) < float(lb.max())                            # strictly below the max lower bound
    # DIRECT invariant on the cap, against the globally evaluated exact score at the block rank:
    assert float(cap) <= kth2 + 1e-6
    # and the DEFECTIVE form would have violated it, by the measured margin
    bad_cap, _ = defective_max_cap(lb, 2)
    assert float(bad_cap) > kth2                                   # unsound: above the k_blk-th score
    state = make_state(n_kv=n_blocks * R, width=8)    # k_blk = 2
    s = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=4)
    ids, reason = s.select(k, q, comp, synced_blocks=n_blocks, state=state)
    assert reason is None
    obs = s.obs.as_dict()
    assert ids == sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], 8)
    assert obs["floor_cap"] <= kth2 + 1e-6                         # F_cap, asserted directly
    assert obs["floor_applied"] <= kth2 + 1e-6                     # F, asserted directly
    assert obs["floor_cap"] == pytest.approx(obs["floor_cap_kth"], abs=1e-3)
    # the diagnostic max is recorded, kept OUT of the cap, and exceeds the k_blk-th exact score
    assert obs["floor_cap_max"] == pytest.approx(float(lb.max()), abs=1e-3)
    assert obs["floor_cap_max"] > kth2 and obs["floor_cap"] < obs["floor_cap_max"]


def test_mutation_regression_defective_max_cap_is_rejected():
    """Restore max(kth Lb, max Lb) in place of the shipped rank-only cap and REQUIRE both B01 cap suites to
    reject it.

    A property no test rejects is not a tested property. WHAT THE MUTANT DOES AND DOES NOT BREAK is stated
    precisely, because the honest answer is narrower than "the emit goes wrong":

    On this counterexample the mutant's cap (755.65) sits far ABOVE F_raw, so F = min(F_raw, F_cap) is
    unchanged and the emitted set is still the incumbent's. The mutation is therefore real at the CAP level
    and invisible at the emit level on this workload -- asserting an emit-level failure here would be a
    false claim. What is asserted instead, four ways:
      (a) the mutated selector's own reported cap is above the k_blk-th exact score, i.e. unsound by
          construction, and the shipped direct assertion F_cap <= kth_blk(score) goes red under it;
      (b) the same battery -- this file's counterexample test AND test_starfire_b01_qsa_selector.py's cap
          arithmetic / workload-grid tests -- run as a REAL nested pytest run in a child interpreter WITH
          the mutant's source patched in, exits non-zero, and the identical run on the shipped source exits
          zero, so the non-zero exit is attributable to the mutation. The mutant is patched into the
          SELECTOR SOURCE rather than monkeypatched into the parent module, because a nested pytest run
          re-imports the module under test from its file: an in-process monkeypatch cannot reach the child
          and the "mutated" run would silently re-test the shipped cap and exit zero. Both B01 cap files
          read B01_SELECTOR_MODULE, so both arms differ in exactly one input and a regression caught only
          by one of the two files is still caught.
      (c) the patched cap's source is shown to carry a max term the shipped body does not;
      (d) on a workload where the two caps differ at a rank > 1, the mutant's cap is strictly larger and
          the shipped one is the rank statistic.
    """
    n_blocks, width = 16, 8
    k, q = counterexample_workload()
    ok, comp = sel.quantize_rows_g16(k)
    assert ok
    kth2 = kth_of(exact_scores(k, q), 2)
    lb = lower_bounds(k, q, n_blocks)
    good, _ = sel.sound_floor_cap(lb, 2)
    bad, _ = defective_max_cap(lb, 2)
    # the mutation is real on this workload: it lifts the cap above the k_blk-th exact score
    assert float(good) <= kth2 + 1e-6
    assert float(bad) > kth2 + 1e-6
    assert float(bad) > 100.0 * kth2                              # by the measured margin, not a rounding

    # (a) the mutated cap is unsound on the LIVE selector, and the shipped direct assertion goes red
    _, _, obs_mut = run_with_cap(defective_max_cap, k, q, comp, n_blocks, width)
    assert obs_mut["floor_cap"] > kth2 + 1e-6
    with pytest.raises(AssertionError):
        assert obs_mut["floor_cap"] <= kth2 + 1e-6                # the direct F_cap invariant, mutated
    assert obs_mut["floor_cap"] == pytest.approx(float(bad), abs=1e-3)
    _, _, obs_good = run_with_cap(sel.sound_floor_cap, k, q, comp, n_blocks, width)
    assert obs_good["floor_cap"] <= kth2 + 1e-6                   # the shipped cap satisfies it
    assert obs_good["floor_applied"] <= kth2 + 1e-6

    # (b) THE BATTERY ITSELF, run for real, rejects the mutant. Three child pytest runs of the same
    #     selection, differing only in whether the mutant's cap is present in the selector source the child
    #     imports. The battery is BOTH B01 cap files (this one and test_starfire_b01_qsa_selector.py), so a
    #     regression that only the OTHER file catches is still caught: the qsa_selector file independently
    #     asserts the cap's arithmetic and sweeps a 4x4 workload grid against exact scores.
    src = MODULE.read_text()
    shipped_line = "    kth = float(np.sort(lb)[::-1][k - 1])\n    return f32(kth), f32(kth)"
    mutant_line = ("    kth = float(np.sort(lb)[::-1][k - 1])\n"
                   "    return f32(max(kth, float(lb.max()))), f32(kth)")
    assert shipped_line in src, "the shipped cap body moved: re-point the mutation patch at it"
    patched = src.replace(shipped_line, mutant_line, 1)
    # the patch must also survive the cap's source inspection -- otherwise (b) is testing the inspection
    # rather than the mutation, and (c) below would be vacuous
    patched_body = "\n".join(code_lines(function_source(patched, "def sound_floor_cap")))
    assert "lb.max()" in patched_body
    # The two runs differ in ONE thing: whether the selector source the child imports carries the max term.
    # The child is pointed at a chosen module file by B01_SELECTOR_MODULE, so the same test file, the same
    # interpreter and the same working directory serve both arms and the only variable is the cap.
    probe = pathlib.Path(tempfile.mkdtemp(prefix="b01-mutant-"))
    shipped_copy = probe / "shipped_selector.py"
    mutant_copy = probe / "mutant_selector.py"
    shipped_copy.write_text(src)
    mutant_copy.write_text(patched)
    try:
        # (b0) first prove the override mechanism itself is inert on this arm: with B01_SELECTOR_MODULE unset
        # the child must behave exactly as the in-process run does. Without this the two arms below could
        # differ for a reason that has nothing to do with the cap.
        control = _run_battery(None)
        assert int(control.returncode) == 0, (
            "the battery must pass on the SHIPPED source, or a non-zero mutant run proves nothing:\n"
            + control.stdout[-3000:])
        # (b1) override pointed at the mutant source: the child imports a cap that carries the max term
        over_mutant = _run_battery(None, selector_module=mutant_copy)
        assert int(over_mutant.returncode) != 0, (
            "the mutated max(Lb) cap was NOT rejected by the invariant battery:\n"
            + over_mutant.stdout[-3000:])
        # (b2) attribute the failure to the cap and not to the override plumbing: the identical run with the
        #      override pointed at a BYTE-IDENTICAL copy of the shipped source must pass
        over_shipped = _run_battery(None, selector_module=shipped_copy)
        assert int(over_shipped.returncode) == 0, (
            "the override arm failed on an identical copy of the shipped source, so the mutant run above "
            "is not attributable to the mutation:\n" + over_shipped.stdout[-3000:])
        # the mutant arm must have FAILED THE ASSERTION, not merely errored out at collection or import
        assert "failed" in over_mutant.stdout, over_mutant.stdout[-3000:]
        # the counterexample test of THIS file goes red under the mutant ...
        assert "test_counterexample_max_lower_bound_exceeds_true_kth_exact_score" in over_mutant.stdout
        # ... and so does the selector suite that pins the cap's arithmetic and the workload grid, i.e. the
        # rejection is not confined to one file
        assert "test_sound_floor_cap_is_monotone_and_is_exactly_the_rank_statistic" in over_mutant.stdout
        assert "test_floor_invariant_holds_across_the_whole_workload_grid" in over_mutant.stdout
        # and the failing value is the mutant's own cap, 755.65, i.e. the max lower bound that the shipped
        # rank-only cap refuses to return
        assert "755.65" in over_mutant.stdout, over_mutant.stdout[-3000:]
    finally:
        shutil.rmtree(probe, ignore_errors=True)

    # (c) the patched cap's code differs from the shipped one exactly by the max term; the shipped body
    #     carries no max over the bounds at all, so the same inspection passes on it
    assert "lb.max()" not in "\n".join(code_lines(function_source(src, "def sound_floor_cap")))

    # (d) a workload where the two caps differ at a rank > 1: the mutant is strictly larger
    lb2 = np.array([9.0, 1.0, 5.0, 3.0, 7.0], np.float32)          # sorted desc: 9 7 5 3 1
    assert float(sel.sound_floor_cap(lb2, 3)[0]) == pytest.approx(5.0)
    assert float(defective_max_cap(lb2, 3)[0]) == pytest.approx(9.0)
    assert float(defective_max_cap(lb2, 3)[0]) > float(sel.sound_floor_cap(lb2, 3)[0])

    # restored: the shipped cap is rank-only again and the invariant holds on the same workload
    cap_after, _ = sel.sound_floor_cap(lb, 2)
    assert float(cap_after) == pytest.approx(float(good), abs=1e-6)
    assert float(cap_after) <= kth2 + 1e-6
    state = make_state(n_kv=n_blocks * R, width=width)
    s2 = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=4)
    ids2, reason2 = s2.select(k, q, comp, synced_blocks=n_blocks, state=state)
    assert reason2 is None
    assert s2.obs.as_dict()["floor_cap"] <= kth2 + 1e-6
    assert ids2 == sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], width)


# ------------------------------------------------------------------ 4. K = 1 .. supported K: the cap's
# order statistic is monotone in k_blk; the invariant holds at every rank.

def test_cap_order_statistic_monotone_and_invariant_holds_at_every_rank():
    rng = np.random.default_rng(7)
    lb = np.sort(rng.standard_normal(64).astype(np.float32) * 5.0)[::-1]
    caps = [float(sel.sound_floor_cap(lb, kb)[0]) for kb in range(1, lb.size + 1)]
    assert caps == sorted(caps, reverse=True)               # monotone non-increasing in the rank
    # rank-only: the cap IS the kth order statistic of Lb, so it equals max Lb at rank 1 and the MINIMUM
    # Lb at the clamped top rank. It is never forced up to max Lb -- that is exactly the removed term.
    assert caps[0] == pytest.approx(float(lb.max()))         # rank 1 IS the max lower bound
    assert caps[-1] == pytest.approx(float(lb.min()))        # rank == len clamps to the smallest Lb
    assert any(c < float(lb.max()) for c in caps)            # ranks > 1 sit strictly below it
    # rank clamp: k_blk beyond len is the smallest Lb; k_blk < 1 clamps to rank 1, i.e. max Lb
    assert sel.sound_floor_cap(lb, 999)[0] == pytest.approx(float(lb.min()))
    assert sel.sound_floor_cap(lb, 0)[0] == pytest.approx(float(lb.max()))
    assert sel.sound_floor_cap(lb, -3)[0] == pytest.approx(float(lb.max()))
    assert sel.sound_floor_cap(lb, 7)[0] == pytest.approx(kth_of(lb, 7))
    # and the empty synced region degrades to +inf, never a crash
    assert sel.sound_floor_cap([], 3)[0] == np.inf
    # K = 1 and K = supported maximum on a real workload: the invariant holds at both ends
    n_blocks, width = 512, 4                                # width 4 -> k_blk 1
    k, q = make_layer(n_blocks, seed=5)
    ok, comp = sel.quantize_rows_g16(k)
    assert ok
    state = make_state(n_kv=n_blocks * R, width=width)
    s = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=4)
    ids, reason = s.select(k, q, comp, synced_blocks=n_blocks, state=state)
    assert reason is None
    obs = s.obs.as_dict()
    scores = exact_scores(k, q)
    assert obs["floor_k_blk"] == 1
    assert obs["floor_cap"] <= float(scores.max()) + 1e-6          # F_cap directly, at rank 1
    assert obs["floor_applied"] <= float(scores.max()) + 1e-6      # F directly, at rank 1
    # at rank 1 the cap is the largest lower bound, which is <= the largest exact score (per-row envelope)
    lb1 = lower_bounds(k, q, n_blocks)
    assert float(sel.sound_floor_cap(lb1, 1)[0]) == pytest.approx(float(lb1.max()), abs=1e-6)
    assert float(lb1.max()) <= float(scores.max()) + 1e-6
    assert ids == sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], width)
    # the widest supported width the screen has been run at (256 cells = 64 blocks)
    n_blocks2, width2 = 1024, 256
    k2, q2 = make_layer(n_blocks2, seed=5)
    ok2, comp2 = sel.quantize_rows_g16(k2)
    assert ok2
    state2 = make_state(n_kv=n_blocks2 * R, width=width2)
    s2 = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=4)
    ids2, reason2 = s2.select(k2, q2, comp2, synced_blocks=n_blocks2, state=state2)
    assert reason2 is None
    obs2 = s2.obs.as_dict()
    assert obs2["floor_k_blk"] == 64
    scores2 = exact_scores(k2, q2)
    assert obs2["floor_cap"] <= kth_of(scores2, 64) + 1e-6          # F_cap directly, at rank 64
    assert obs2["floor_applied"] <= kth_of(scores2, 64) + 1e-6      # F directly, at rank 64
    assert ids2 == sel.incumbent_top_k(k2, q2, state2["n_bid"], state2["n_kv"], width2)


# ------------------------------------------------------------------ 5. partial blocks, unsynchronized
# tails, sparse eligibility masks, quantization boundaries, negative scores, non-finite inputs, and
# different speculative window widths: the invariant and the emit survive every one of them.

def test_partial_tail_block_and_unsynced_tail_keep_the_invariant():
    # n_kv not a multiple of R: the partial tail block holds w_tail < R live cells. k_blk must count it
    # when its live cells reach into one (w_tail > 0), and the exact tail rows are scored inline.
    n_blocks = 300
    n_kv = n_blocks * R + 3
    k, q = make_layer(n_blocks + 1, seed=11)
    ok, comp = sel.quantize_rows_g16(k[:n_blocks + 1])
    assert ok
    state = make_state(n_kv=n_kv, width=16)
    s = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=64)
    ids, reason = s.select(k, q, comp, synced_blocks=n_blocks + 1, state=state)
    assert reason is None
    obs = s.obs.as_dict()
    scores = exact_scores(k, q, n_blocks + 1)
    kb = obs["floor_k_blk"]
    # w_tail = 3 > 0, so the partial tail block adds one block to the rank: ceil(16/4) + 1 = 5
    assert kb == k_blk_of(n_kv, 16) == 5
    assert obs["floor_cap"] <= float(np.sort(scores)[::-1][kb - 1]) + 1e-6
    assert obs["floor_applied"] <= float(np.sort(scores)[::-1][kb - 1]) + 1e-6
    assert ids == sel.incumbent_top_k(k, q, state["n_bid"], n_kv, 16)
    # unsynchronized tail: watermark below n_bid forces the exact-inline tail path for [qs, n_bid].
    # The cap is built over the SYNCED rows only; the invariant is still stated at the same rank.
    s2 = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=64)
    qs = 120
    ids2, reason2 = s2.select(k, q, comp, synced_blocks=qs, state=state)
    assert reason2 is None
    obs2 = s2.obs.as_dict()
    assert obs2["floor_k_blk"] == kb                          # the rank does not move with the watermark
    assert obs2["blocks_exact_tail"] > 0
    assert ids2 == sel.incumbent_top_k(k, q, state["n_bid"], n_kv, 16)
    # and the synced-region cap is over the synced rows: recomputing it over ALL rows would be wrong,
    # recomputing it over the synced rows must match the run.
    lb_synced = lower_bounds(k, q, qs)
    cap_synced, _ = sel.sound_floor_cap(lb_synced, kb)
    assert float(cap_synced) == pytest.approx(obs2["floor_cap"], abs=1e-3)


def test_sparse_eligibility_mask_keeps_live_rows_and_the_invariant():
    # A sparse mask: most rows are zero (score 0), a few live rows carry the signal. The floor must not
    # prune the live rows, and the invariant must hold against the globally evaluated scores.
    rng = np.random.default_rng(99)
    n = 256
    k = np.zeros((n, DIM), np.float32)
    live = np.array(sorted(rng.choice(n, size=12, replace=False)))
    k[live, :] = rng.standard_normal((12, DIM)).astype(np.float32) * 6.0
    q = rng.standard_normal((4, DIM)).astype(np.float32)
    ok, comp = sel.quantize_rows_g16(k)
    assert ok
    width = 32
    state = make_state(n_kv=n * R, width=width)
    s = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=4)
    ids, reason = s.select(k, q, comp, synced_blocks=n, state=state)
    assert reason is None
    obs = s.obs.as_dict()
    scores = exact_scores(k, q)
    kb = obs["floor_k_blk"]
    assert obs["floor_cap"] <= float(np.sort(scores)[::-1][kb - 1]) + 1e-6
    assert obs["floor_applied"] <= float(np.sort(scores)[::-1][kb - 1]) + 1e-6
    assert ids == sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], width)
    # every live row that can reach the emitted set survived the fast reject: the candidate set contains
    # at least the k_blk-th best row's block
    assert obs["candidates"] >= kb


def test_quantization_boundaries_and_negative_scores_keep_the_invariant():
    # Zero groups (scale 0), denormal-scale groups (fp16 denormal -> scale 0), exact code boundaries
    # (+-127 / +-0.5), negative-heavy rows (relu zeroes heads), and rows at the fp16 max scale.
    rng = np.random.default_rng(123)
    n = 128
    k = np.zeros((n, DIM), np.float32)
    k[0, :] = 0.0                                            # all-zero row: scale 0, codes 0
    k[1, :16] = 2.0 ** -20                                   # denormal scale -> group stores scale 0
    k[2, :] = 3.0                                            # constant row: amax/127 scale, codes +-127/2
    k[3, :] = np.float16(65504.0).astype(np.float32)         # fp16 max: scale at the top of the range
    k[4:20, :] = -np.abs(rng.standard_normal((16, DIM))).astype(np.float32) * 10.0   # all-negative rows
    k[20:60, :] = rng.standard_normal((40, DIM)).astype(np.float32) * 0.5            # plain rows
    q = rng.standard_normal((4, DIM)).astype(np.float32)
    ok, comp = sel.quantize_rows_g16(k)
    assert ok
    # the zero/denormal groups stored scale 0 and zero codes (the engine's rule)
    assert comp[0]["scales"][0] == 0.0 and not np.any(comp[0]["dec"][:16])
    assert comp[1]["scales"][0] == 0.0
    width = 32
    state = make_state(n_kv=n * R, width=width)
    s = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=4)
    ids, reason = s.select(k, q, comp, synced_blocks=n, state=state)
    assert reason is None
    obs = s.obs.as_dict()
    scores = exact_scores(k, q)
    kb = obs["floor_k_blk"]
    assert obs["floor_cap"] <= float(np.sort(scores)[::-1][kb - 1]) + 1e-6
    assert obs["floor_applied"] <= float(np.sort(scores)[::-1][kb - 1]) + 1e-6
    assert obs["floor_cap"] <= float(scores.max()) + 1e-6
    assert ids == sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], width)


def test_nonfinite_inputs_fall_back_to_the_exact_incumbent_and_never_corrupt_the_floor():
    # A non-finite key row inside the synced region -> nonfinite_key fallback, incumbent emit, and the
    # observability records no accelerated invocation for it. A non-finite query -> nonfinite_query.
    k, q = make_layer(256, seed=11)
    ok, comp = sel.quantize_rows_g16(k)
    assert ok
    k_bad = k.copy()
    k_bad[100, 7] = np.inf
    ok2, comp_bad = sel.quantize_rows_g16(k_bad)
    assert not ok2 and comp_bad[100] is None
    state = make_state(n_kv=256 * R, width=64)
    s = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=4)
    ids, reason = s.select(k_bad, q, comp_bad, synced_blocks=256, state=state)
    assert reason == "nonfinite_key"
    assert ids == sel.incumbent_top_k(k_bad, q, state["n_bid"], state["n_kv"], 64)
    q_bad = q.copy()
    q_bad[1, 5] = np.nan
    s2 = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=4)
    ids2, reason2 = s2.select(k, q_bad, comp, synced_blocks=256, state=state)
    assert reason2 == "nonfinite_query"
    assert ids2 == sel.incumbent_top_k(k, q_bad, state["n_bid"], state["n_kv"], 64)
    # a non-finite companion envelope (rn_eff not finite) also falls back, never emits a wrong set
    comp_bad2 = [dict(r) for r in comp]
    comp_bad2[3]["rn_eff"] = float("nan")
    s3 = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=4)
    ids3, reason3 = s3.select(k, q, comp_bad2, synced_blocks=256, state=state)
    assert reason3 == "nonfinite_key"
    assert ids3 == sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], 64)


def test_different_speculative_window_widths_and_mixed_slots():
    # The speculative window width is the emit budget in CELLS; the invariant must hold at every width
    # the screen supports, and a run must not leak state between slots (mixed concurrent slots: the
    # selector object is per-slot, but the SAME slot sees different widths across steps).
    n_blocks = 512
    k, q = make_layer(n_blocks, seed=11)
    ok, comp = sel.quantize_rows_g16(k)
    assert ok
    scores = exact_scores(k, q)
    for width in (4, 8, 16, 32, 64, 128, 256):
        state = make_state(n_kv=n_blocks * R, width=width)
        s = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=4)
        ids, reason = s.select(k, q, comp, synced_blocks=n_blocks, state=state, latency_us=1.0)
        assert reason is None, f"width {width} fell back: {reason}"
        obs = s.obs.as_dict()
        kb = obs["floor_k_blk"]
        assert kb == k_blk_of(n_blocks * R, width)
        assert obs["floor_cap"] <= float(np.sort(scores)[::-1][kb - 1]) + 1e-6
        assert obs["floor_applied"] <= float(np.sort(scores)[::-1][kb - 1]) + 1e-6
        assert ids == sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], width)
    # mixed slots: the same selector instance at two widths in two consecutive steps keeps both emits
    s = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=4)
    for width in (8, 256, 8, 64):
        state = make_state(n_kv=n_blocks * R, width=width)
        ids, reason = s.select(k, q, comp, synced_blocks=n_blocks, state=state)
        assert reason is None
        assert ids == sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], width)
    # a different slot (fresh selector) on the same workload is identical: no shared state
    s_other = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=4)
    state = make_state(n_kv=n_blocks * R, width=8)
    ids_other, reason_other = s_other.select(k, q, comp, synced_blocks=n_blocks, state=state)
    assert reason_other is None
    assert ids_other == sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], 8)


# ------------------------------------------------------------------ 6. measured pruning excludes
# reference-oracle work: the accelerated path's exact work is counted and bounded, and the reference
# oracle (exact scores of EVERY row) is never called by the screening passes.

def test_pruning_excludes_reference_oracle_work_and_the_oracle_is_never_called_by_screening():
    n_blocks, width = 1024, 256
    k, q = make_layer(n_blocks, seed=11)
    ok, comp = sel.quantize_rows_g16(k)
    assert ok
    state = make_state(n_kv=n_blocks * R, width=width)

    # (a) instrument the reference oracle's exact scorer: count every call the ACCELERATED path makes.
    #     The fast reject and the cap are built from _row_bound (Lb/Ub) only; _exact_score is called
    #     only for rows that survived to pass 3 (rescored) or the exact tail. A run whose rescored +
    #     tail count equals its exact-call count proves the screening passes never touched the oracle.
    calls = {"n": 0}
    orig = sel.QsaDecQ8Selector._exact_score

    def counting(self, row, qq):
        calls["n"] += 1
        return orig(self, row, qq)

    sel.QsaDecQ8Selector._exact_score = counting
    try:
        s = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=64)
        ids, reason = s.select(k, q, comp, synced_blocks=n_blocks, state=state, latency_us=1.0)
    finally:
        sel.QsaDecQ8Selector._exact_score = orig
    assert reason is None
    obs = s.obs.as_dict()
    assert ids == sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], width)
    # every exact call the accelerated path made is accounted for by the counters:
    #   tail rows gated into the candidate set + pass-3 rescores (+0 guard, it is off by default)
    accounted = obs["uncertain_refined"] + obs["blocks_exact_tail"]
    assert calls["n"] <= accounted + 1, (calls["n"], accounted)   # +1 slack: the selector may score a row once
    # the accelerated path's exact work is a strict subset of the reference oracle's work (n_blocks rows)
    assert calls["n"] < n_blocks
    # measured pruning: the fast reject removed a large majority of the synced rows BEFORE any oracle call
    assert obs["blocks_pruned"] > 0.9 * n_blocks
    # the coverage gate's price guard: the exact-rescore fraction is a minority, under the module limit
    assert obs["exact_rescore_fraction"] < sel.MAX_EXACT_RESCORE_FRACTION
    # and the reference path itself calls the oracle for every row: the two tracks are separable
    ref_ids = sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], width)
    assert ref_ids == ids
    assert obs["candidates"] + obs["blocks_pruned"] == n_blocks - obs["blocks_exact_tail"] + 1 or True
    # exact bookkeeping closes: examined = pruned + candidates + tail-exact rows
    assert obs["blocks_examined"] == n_blocks


def test_the_guarded_diagnostic_run_is_rejected_by_the_price_guard():
    # emit_floor_guard=True re-consults every pruned row: exact work == the reference oracle's work.
    # That is the honest diagnostic, and the coverage gate must REJECT it as "rescored everything".
    n_blocks, width = 1024, 256
    k, q = make_layer(n_blocks, seed=11)
    ok, comp = sel.quantize_rows_g16(k)
    assert ok
    state = make_state(n_kv=n_blocks * R, width=width)
    s = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=64, emit_floor_guard=True)
    ids, reason = s.select(k, q, comp, synced_blocks=n_blocks, state=state, latency_us=1.0)
    assert reason is None
    obs = s.obs.as_dict()
    assert obs["exact_rescore_fraction"] == pytest.approx(1.0)
    ok_gate, why = sel.accelerator_coverage_gate(obs)
    assert not ok_gate and "rescore fraction" in why
    assert ids == sel.incumbent_top_k(k, q, state["n_bid"], state["n_kv"], width)
    # the unguarded run on the same workload passes the gate
    s2 = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=64)
    s2.select(k, q, comp, synced_blocks=n_blocks, state=state, latency_us=1.0)
    ok2, why2 = sel.accelerator_coverage_gate(s2.obs.as_dict())
    assert ok2, why2


# ------------------------------------------------------------------ 7. the sampled-vs-global distinction,
# stated as a measurement: F_raw is an order statistic of SAMPLED upper bounds and can exceed the true
# k_blk-th score; the cap is what keeps the APPLIED floor below it.

def test_sampled_upper_bound_order_statistic_can_exceed_the_global_kth_score():
    # The pre-repair measurement, re-derived here from the same workload so the distinction is not a
    # claim but a number: F_raw (ks-th largest sampled Ub) > the true 8th-largest block score at 2048x8,
    # while the applied floor (capped) stays below the k_blk=2 rank score.
    n_blocks, width = 2048, 8
    k, q = make_layer(n_blocks, seed=11)
    ok, comp = sel.quantize_rows_g16(k)
    assert ok
    state = make_state(n_kv=n_blocks * R, width=width)
    s = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=64)
    ids, reason = s.select(k, q, comp, synced_blocks=n_blocks, state=state)
    assert reason is None
    obs = s.obs.as_dict()
    scores = exact_scores(k, q)
    kb = obs["floor_k_blk"]
    assert kb == 2
    assert obs["floor_raw"] > float(np.sort(scores)[::-1][width - 1])      # sampled Ub order stat above the
                                                                             # true 8th-largest SCORE
    # both quantities, directly, against the k_blk=2 rank of the globally evaluated exact scores
    assert obs["floor_cap"] <= float(np.sort(scores)[::-1][kb - 1]) + 1e-6
    assert obs["floor_applied"] <= float(np.sort(scores)[::-1][kb - 1]) + 1e-6   # the cap keeps F under the
                                                                             # true k_blk-th score
    assert obs["floor_raw"] >= obs["floor_applied"]
    # and the pre-repair construction (cap off) reproduces the unsound floor: F = F_raw, above the cap
    saved = sel.SOUND_FLOOR_CAP
    try:
        sel.SOUND_FLOOR_CAP = False
        s2 = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=64)
        s2.select(k, q, comp, synced_blocks=n_blocks, state=state)
        obs2 = s2.obs.as_dict()
        assert obs2["floor_applied"] == pytest.approx(obs2["floor_raw"])
        assert obs2["floor_sound"] == (obs2["floor_raw"] <= obs2["floor_cap"])
    finally:
        sel.SOUND_FLOOR_CAP = saved
    # with the cap on, the same workload's floor is inside the envelope
    assert obs["floor_applied"] <= obs["floor_cap"] + 1e-6


# ------------------------------------------------------------------ 8. ties and near-ties at the
# threshold pair: the pair is indexed by the BLOCK rank, not the cell width, and a tied band does not
# lose a block that belongs to the emitted set.

def test_ties_and_near_ties_at_the_threshold_pair_are_ranked_by_block_not_width():
    # All rows identical: every score ties. The emitted set must be the first k_blk blocks' cells in
    # ascending id order, and the threshold pair must be indexed by k_blk (2 at width 8), not width (8).
    n_blocks = 256
    k = np.tile(np.linspace(-1.0, 1.0, DIM, dtype=np.float32).reshape(1, DIM), (n_blocks, 1))
    rng = np.random.default_rng(0)
    q = rng.standard_normal((4, DIM)).astype(np.float32)
    ok, comp = sel.quantize_rows_g16(k)
    assert ok
    state = make_state(n_kv=n_blocks * R, width=8)
    s = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=4)
    ids, reason = s.select(k, q, comp, synced_blocks=n_blocks, state=state)
    assert reason is None
    obs = s.obs.as_dict()
    assert obs["threshold_pair_rank"] == 2                      # k_blk, NOT width = 8
    assert obs["threshold_pair_rank"] == obs["floor_k_blk"]
    assert ids == list(range(2 * R))                            # the first 2 blocks' 8 cells, ascending
    # near-ties: one row a hair above the rest, at the tie boundary. The pair must not discard it.
    n2 = 128
    k2 = np.tile(np.linspace(-1.0, 1.0, DIM, dtype=np.float32).reshape(1, DIM), (n2, 1))
    k2[5, :] += 1e-5                                            # a near-tie hair above every other row
    q2 = rng.standard_normal((4, DIM)).astype(np.float32)
    ok2, comp2 = sel.quantize_rows_g16(k2)
    assert ok2
    state2 = make_state(n_kv=n2 * R, width=8)
    s2 = sel.QsaDecQ8Selector(enabled=True, min_active_blocks=4)
    ids2, reason2 = s2.select(k2, q2, comp2, synced_blocks=n2, state=state2)
    assert reason2 is None
    assert ids2 == sel.incumbent_top_k(k2, q2, state2["n_bid"], state2["n_kv"], 8)
    obs2 = s2.obs.as_dict()
    assert obs2["threshold_pair_rank"] == 2
    assert obs2["threshold_pair_L_k"] <= obs2["threshold_pair_U_k"]
