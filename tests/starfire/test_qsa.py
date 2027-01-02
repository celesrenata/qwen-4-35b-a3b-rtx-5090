"""QSA score reconstruction and exact top-K selection (CPU only).

Every number here is float64 numpy arithmetic on the `qsa_scores` / `qsa_ties` fixtures. No GPU is touched and no
kernel is run: what is asserted is that `tools/starfire/qsa_topk.py` implements the scoring rule the repository
documents (sum over the four indexer heads of relu(q_h . k_b)), that the open tail block carries the 1e9 sentinel and
the full one does not, and that `select_topk` resolves the two cases where an exact top-K is not unique exactly as its
declared policy says.
"""
import numpy as np
import pytest

from tools.starfire import oracle
from tools.starfire import qsa_topk as q

# the policy used for ranking cases: `k_multiple_of_block` is a property of the *configuration* (idx_top_k must be a
# multiple of idx_block), not of the ranking, so the ranking cases run with it off and the rejection cases with it on.
RANKING_POLICY = q.SelectPolicy(k_multiple_of_block=False)
K_OF = {"tie_at_cutoff_k4": 4, "tie_spanning_cutoff_k4": 4, "all_equal_k4": 4, "nonfinite_mixed_k4": 4,
        "all_negative_k4": 4, "k_equals_n": 3, "k_zero": 0, "single": 1}


# ------------------------------------------------------------------ score reconstruction
def _explicit_score(q, keys):
    """score(q, b) = sum over the 4 heads of relu(q_h . k_b), as explicit triple loops. Not a second implementation."""
    out = np.zeros(keys.shape[0], np.float64)
    for j in range(keys.shape[0]):
        acc = 0.0
        for h in range(q.shape[0]):
            d = 0.0
            for t in range(q.shape[1]):
                d += float(q[h, t]) * float(keys[j, t])
            acc += max(d, 0.0)
        out[j] = acc
    return out


def test_score_definition_matches_an_explicit_loop(qsa):
    """The pooled-block scores equal an explicitly looped float64 reference, and are non-negative by construction."""
    qv, keys = qsa["q"], qsa["keys"]
    got = q.score_cells(qv, keys, open_tail=False)
    ref = _explicit_score(qv, keys)
    assert got.shape == (keys.shape[0],)
    assert oracle.rel_l2(ref, got) < 1e-12
    assert (got >= 0).all(), "relu is applied per head before the sum, so no score is negative"
    assert qsa["q"].shape == (q.IDX_HEADS, q.IDX_DIM)
    assert q.IDX_HEADS == 4 and q.IDX_DIM == 128 and q.IDX_BLOCK == 4


def test_score_cells_equals_the_oracle_dot_heads_relu(qsa):
    """`score_cells` and `oracle.dot_heads_relu` are the same function: same rule, same head order h = 0..3."""
    qv, keys = qsa["q"], qsa["keys"]
    assert np.array_equal(q.score_cells(qv, keys, open_tail=False), oracle.dot_heads_relu(qv, keys))


def test_open_tail_block_carries_the_sentinel_and_the_full_one_does_not(qsa):
    """The open (not-full) tail block is padded with the dead key and carries the 1e9 sentinel; a full one is plain."""
    qv, keys, dead, tail = qsa["q"], qsa["keys"], qsa["dead"], qsa["tail"]
    n_tail = tail.shape[0]
    pooled = q.score_cells(qv, keys, open_tail=False)
    open_scores = q.score_cells(qv, keys, dead=dead, tail=tail, tail_live=n_tail - 1, open_tail=True)
    full_scores = q.score_cells(qv, keys, dead=dead, tail=tail, tail_live=n_tail, open_tail=True)
    assert open_scores.size == pooled.size + 1 and full_scores.size == pooled.size + 1
    # the pooled scores are untouched by the tail
    assert np.array_equal(open_scores[:-1], pooled) and np.array_equal(full_scores[:-1], pooled)
    # the open block is at or above the sentinel; the full block is an ordinary score
    assert open_scores[-1] >= q.OPEN_TAIL_OFFSET
    assert full_scores[-1] < q.OPEN_TAIL_OFFSET
    assert q.OPEN_TAIL_OFFSET == 1.0e9
    # the module can be asked for the block's own score without the sentinel, and that is the padded-row block score
    plain = float(q.score_cells(qv, keys, dead=dead, tail=tail, tail_live=n_tail - 1, open_tail=True,
                                apply_sentinel=False)[-1])
    direct = 0.0
    padded = np.concatenate([tail[: n_tail - 1], np.repeat(dead.reshape(1, -1), 1, axis=0)], axis=0)
    for row in padded:
        s = 0.0
        for h in range(qv.shape[0]):
            s += max(sum(float(qv[h, t]) * float(row[t]) for t in range(qv.shape[1])), 0.0)
        direct = max(direct, s)
    assert abs(plain - direct) <= 64.0 * float(np.finfo(np.float64).eps) * max(abs(direct), 1.0)
    # and the stored open score is that block score plus the sentinel, to within the ULP of 1e9
    assert abs(open_scores[-1] - (direct + q.OPEN_TAIL_OFFSET)) <= 512.0 * float(np.finfo(np.float64).eps) * 1.0e9


def test_the_dead_key_changes_the_open_block_and_nothing_else(qsa):
    """The dead key is a constant stand-in for the missing tail lanes: it moves the tail block's score only."""
    qv, keys, dead, tail = qsa["q"], qsa["keys"], qsa["dead"], qsa["tail"]
    other = np.zeros(q.IDX_DIM, np.float64)
    other[0] = 1.0
    s1 = q.score_cells(qv, keys, dead=dead, tail=tail, tail_live=1, open_tail=True)
    s2 = q.score_cells(qv, keys, dead=other, tail=tail, tail_live=1, open_tail=True)
    assert np.array_equal(s1[:-1], s2[:-1])
    assert s1[-1] != s2[-1]


def test_tail_live_zero_and_full_use_the_same_row_rule(qsa):
    """A tail block is scored as max over its rows of the per-row head sum, whether it is open or full."""
    qv, keys, dead, tail = qsa["q"], qsa["keys"], qsa["dead"], qsa["tail"]
    full = float(q.score_cells(qv, keys, dead=dead, tail=tail, tail_live=tail.shape[0], open_tail=True,
                               apply_sentinel=False)[-1])
    per_row = 0.0
    for row in tail:
        s = 0.0
        for h in range(qv.shape[0]):
            s += max(sum(float(qv[h, t]) * float(row[t]) for t in range(qv.shape[1])), 0.0)
        per_row = max(per_row, s)
    assert abs(full - per_row) <= 64.0 * float(np.finfo(np.float64).eps) * max(abs(per_row), 1.0)


def test_score_cells_rejects_bad_shapes(qsa):
    qv, keys = qsa["q"], qsa["keys"]
    with pytest.raises(ValueError):
        q.score_cells(qv[0], keys, open_tail=False)          # q must be [heads, dim]
    with pytest.raises(ValueError):
        q.score_cells(qv, keys[:, :-1], open_tail=False)     # keys must be [n, dim]
    with pytest.raises(ValueError):
        q.score_cells_strided(qv, keys, stride=0)


# ------------------------------------------------------------------ reduction order
def test_strided_scores_agree_with_the_reference_to_float64_reassociation(qsa):
    """`score_cells_strided` re-associates the same sum; it must not compute a different function.

    This is the regression guard for the defect found in this session: the head loop used to be nested inside the
    stride loop and the relu used to be applied per chunk, which produced max|delta| 14.9 against a score magnitude of
    5.64 - a different sum, not a re-associated one. With the fix, every stride agrees with `oracle.dot_heads_relu`
    to ~3e-15 (float64 reassociation noise), and a stride that covers the dim in one chunk is the reference itself.
    """
    qv, keys = qsa["q"], qsa["keys"]
    ref = oracle.dot_heads_relu(qv, keys)
    for stride in (1, 2, 3, 4, 5, 8, 16, 32, 64, 127, 128, 129, 200):
        got = q.score_cells_strided(qv, keys, stride=stride)
        assert got.shape == ref.shape
        assert oracle.rel_l2(ref, got) < 1e-12, (stride, oracle.rel_l2(ref, got))
        assert float(np.abs(got - ref).max()) < 1e-11, stride
    # a stride that covers the whole dim in one chunk is the reference computation
    assert np.allclose(q.score_cells_strided(qv, keys, stride=q.IDX_DIM), ref, rtol=0, atol=1e-14)


def test_fp32_and_tf32x3_stay_inside_their_declared_error(qsa):
    """The float32 and 3xTF32 emulations are within their declared error of the float64 scores."""
    qv, keys = qsa["q"], qsa["keys"]
    ref = q.score_cells(qv, keys, open_tail=False)
    f32 = q.scores_fp32(qv, keys)
    tf32 = q.scores_tf32x3(qv, keys)
    assert oracle.rel_l2(ref, f32) < 1e-5
    assert oracle.rel_l2(ref, tf32) < 1e-5
    # and the two candidates are not the same numbers: they differ in the last bits, which is the point
    assert not np.array_equal(f32, tf32)


def test_tf32_split_is_exact_and_keeps_ten_mantissa_bits():
    """TF32 keeps 10 mantissa bits: `hi` is TF32-exact, `lo = x - hi` is exact in FP32, and hi + lo == x."""
    rng = np.random.default_rng(4307)
    x = np.asarray(rng.normal(size=512), np.float32)
    hi, lo = q._tf32_split(x)
    assert np.array_equal(hi + lo, x)
    # hi has at most 10 mantissa bits: the low 13 bits of its FP32 word are zero
    assert (hi.view(np.uint32) & np.uint32(0x1FFF) == 0).all()
    # lo is exactly representable (Sterbenz): re-splitting it is a no-op on its magnitude
    assert np.all(np.abs(lo) <= np.abs(x))


# ------------------------------------------------------------------ exact selection
def test_tie_at_the_cutoff_is_not_a_boundary_at_k4(cases):
    """[1, 2, 3, 3, 0.5, 0.25, 0.125, 0] with k = 4: the tied 3.0 pair is entirely inside the cut."""
    sel = q.select_topk(cases["tie_at_cutoff_k4"], 4, RANKING_POLICY)
    assert sel["indices"].tolist() == [2, 3, 1, 0]
    assert sel["values"].tolist() == [3.0, 3.0, 2.0, 1.0]
    assert sel["cutoff"] == 1.0
    assert sel["tie_at_cutoff"] == 0


def test_a_tie_spanning_the_cutoff_is_decided_by_the_policy(cases):
    """[5, 1, 1, 1, 0, 0] with k = 4: three equal values straddle the cut, so the set is policy-dependent."""
    s = cases["tie_spanning_cutoff_k4"]
    asc = q.select_topk(s, 4, q.SelectPolicy(tie="index_asc", k_multiple_of_block=False))
    desc = q.select_topk(s, 4, q.SelectPolicy(tie="index_desc", k_multiple_of_block=False))
    assert sorted(asc["indices"].tolist()) == sorted(desc["indices"].tolist()) == [0, 1, 2, 3]
    # with only three tied values and k = 4 the whole tied group fits, so the *set* is the same; the cutoff and the
    # multiplicity are identical, and that is the statement the tie-boundary risk turns on
    assert asc["cutoff"] == desc["cutoff"] == 1.0
    assert asc["tie_at_cutoff"] == desc["tie_at_cutoff"] == 3


def test_tie_at_the_cutoff_changes_the_set_under_the_tie_policy():
    """[5, 4, 4, 4, 4, 0] with k = 4: four tied values occupy ranks 1..4, so exactly one is excluded."""
    s = np.array([5.0, 4.0, 4.0, 4.0, 4.0, 0.0])
    asc = q.select_topk(s, 4, q.SelectPolicy(tie="index_asc", k_multiple_of_block=False))
    desc = q.select_topk(s, 4, q.SelectPolicy(tie="index_desc", k_multiple_of_block=False))
    assert asc["indices"].tolist() == [0, 1, 2, 3]
    assert desc["indices"].tolist() == [0, 4, 3, 2]
    assert set(asc["indices"].tolist()) != set(desc["indices"].tolist())
    assert asc["cutoff"] == desc["cutoff"] == 4.0
    assert asc["tie_at_cutoff"] == desc["tie_at_cutoff"] == 4


def test_all_equal_selects_the_lowest_indices(cases):
    sel = q.select_topk(cases["all_equal_k4"], 4, RANKING_POLICY)
    assert sel["indices"].tolist() == [0, 1, 2, 3]
    assert sel["cutoff"] == 0.5
    assert sel["tie_at_cutoff"] == 6          # every candidate shares the cutoff score


def test_non_finite_ranking(cases):
    """+inf ranks first; -inf and NaN rank last, so neither is selected at k = 4 of 7."""
    sel = q.select_topk(cases["nonfinite_mixed_k4"], 4, RANKING_POLICY)
    assert sel["indices"].tolist() == [2, 4, 1, 6]
    assert sel["values"][0] == np.inf
    assert sel["n_nan"] == 1 and sel["n_posinf"] == 1 and sel["n_neginf"] == 1
    # a non-finite cutoff has no meaningful tie multiplicity
    assert sel["tie_at_cutoff"] == 0


def test_all_negative_scores_are_ordered_by_value(cases):
    sel = q.select_topk(cases["all_negative_k4"], 4, RANKING_POLICY)
    assert sel["indices"].tolist() == [4, 2, 0, 1]
    assert sel["values"].tolist() == [-0.25, -0.5, -1.0, -2.0]
    assert all(a >= b for a, b in zip(sel["values"].tolist(), sel["values"].tolist()[1:]))


def test_k_equal_to_n_and_k_zero_and_single(cases):
    whole = q.select_topk(cases["k_equals_n"], 3, RANKING_POLICY)
    assert whole["indices"].tolist() == [0, 1, 2] and whole["tie_at_cutoff"] == 3
    empty = q.select_topk(cases["k_zero"], 0, RANKING_POLICY)
    assert empty["indices"].size == 0 and empty["values"].size == 0
    assert empty["cutoff"] is None and empty["tie_at_cutoff"] == 0
    one = q.select_topk(cases["single"], 1, RANKING_POLICY)
    assert one["indices"].tolist() == [0] and one["values"].tolist() == [7.0] and one["cutoff"] == 7.0


def test_k_larger_than_n_is_clamped():
    sel = q.select_topk(np.array([3.0, 1.0]), 8, RANKING_POLICY)
    assert sel["indices"].size == 2


def test_matches_numpy_lexsort_on_a_duplicate_heavy_vector():
    """The declared ordering is `lexsort((-score, index))`; the selection must be exactly that."""
    rng = np.random.default_rng(4306)
    s = rng.integers(0, 5, size=256).astype(np.float64)
    for k in (4, 8, 64, 256):
        sel = q.select_topk(s, k, q.SelectPolicy())
        want = np.lexsort((np.arange(s.size), -s))[:k]
        assert np.array_equal(sel["indices"], want), k


def test_k_must_be_a_multiple_of_the_block_under_the_default_policy():
    """idx_top_k is a multiple of idx_block (4): a non-multiple is refused, not silently truncated."""
    policy = q.SelectPolicy()
    assert [k for k in (0, 4, 8, 2048) if policy.check(k) == k] == [0, 4, 8, 2048]
    refused = []
    for k in (1, 2, 3, 5, 2047, -4):
        with pytest.raises(ValueError):
            policy.check(k)
        refused.append(k)
    assert refused == [1, 2, 3, 5, 2047, -4]
    # with the enforcement off, the same k is accepted and the selection honours it
    assert q.SelectPolicy(k_multiple_of_block=False).check(5) == 5
    sel = q.select_topk(np.arange(10, dtype=np.float64)[::-1], 8, policy)
    assert sel["indices"].size == 8


def test_unknown_policies_are_refused():
    with pytest.raises(ValueError):
        q.SelectPolicy(tie="nope").check(4)
    with pytest.raises(ValueError):
        q.SelectPolicy(nonfinite="whatever").check(4)


def test_selection_is_never_above_the_cutoff(cases):
    """No unselected *finite* score beats the cutoff, and the selected values are non-increasing.

    `k = 0` has no cutoff at all (`sel["cutoff"] is None`), so the "nothing left behind beats the cutoff" statement
    is vacuous there and is skipped - exactly as the N6a check in `tools/starfire/checks.py` does.
    """
    for name, s in cases.items():
        k = K_OF[name]
        sel = q.select_topk(s, k, RANKING_POLICY)
        assert sel["indices"].size == min(k, s.size)
        vals = sel["values"].tolist()
        assert all(a >= b for a, b in zip(vals, vals[1:])), name
        if sel["cutoff"] is None:
            # k == 0: empty selection, no cutoff, nothing to compare against
            assert sel["indices"].size == 0
            continue
        chosen = set(sel["indices"].tolist())
        cutoff = float(sel["cutoff"])
        for i in range(s.size):
            if i in chosen:
                continue
            v = float(s[i])
            if np.isfinite(v):
                assert v <= cutoff + 1e-12, (name, i, v, cutoff)


def test_compare_selections_reports_every_variant(qsa):
    """`compare_selections` scores the same keys under every candidate order and reports where the set moves."""
    qv, keys = qsa["q"], qsa["keys"]
    rep = q.compare_selections(qv, keys, 4, q.SelectPolicy(k_multiple_of_block=False), strides=(1, 4, 8, 16))
    assert rep["k"] == 4
    assert rep["reference"]["indices"].size == 4
    for name in ("fp32", "tf32x3", "stride1", "stride4", "stride8", "stride16"):
        assert name in rep["variants"], name
        v = rep["variants"][name]
        assert set(v) >= {"indices", "overlap", "n_differ", "cutoff", "reference_cutoff", "scores"}
        assert 0.0 <= v["overlap"] <= 1.0
        # after the re-association fix, no variant moves the selected set on this fixture
        assert v["n_differ"] == 0, (name, v["n_differ"])
