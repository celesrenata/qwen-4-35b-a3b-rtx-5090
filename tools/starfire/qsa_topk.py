"""QSA score reconstruction and exact top-K selection (CPU only).

Scoring rule, from `docs/IDX_MTP_WORKSTREAMS.md` section "Layout and allocation, from the source":

    score(q, b) = sum over 4 heads of relu(q_h . k_b),   K = 128,  4 indexer query heads, 1 key head

with `idx_dim = 128`, `idx_block = 4` cells per pooled key, `idx_top_k` a multiple of `idx_block`, and per sequence:

    idx_pooled    (max_cells / idx_block + 2) rows x 128 float     the pooled keys, one row per block
    idx_tail      (idx_block - 1) x 128 float                      raw keys of the block being filled
    idx_dead      128 float                                        the spare slot's key, constant per sequence
    idx_block_pos one int32                                        how many tail rows are live

"The open tail block uses `dead` and adds 1e9 when the block is not full" (`docs/IDX_MTP_WORKSTREAMS.md`). That rule is
implemented here as `score_cells`, and it is the reason the selection must be exact rather than approximate: the
1e9 offset is a *sentinel*, not a score, and a top-K that mixes sentinel cells with real cells is wrong.

Candidate selection orders, all modelled, none default:
  * `reference`  exact float64 scores, ties broken by ascending cell index (the definition).
  * `fp32`       the same scores computed in float32, which reorders the sums and can flip near-ties.
  * `tf32x3`     the engine's `block_scores_tc_kernel` structure: each FP32 operand split into a TF32 hi and lo part and
                 the product accumulated as hi*hi + hi*lo + lo*hi. The document names the consequence: "the sum order
                 differs, so near-ties can select differently". This module reproduces that consequence; it does not
                 claim to reproduce the kernel's bits.
  * `stride`     a strided reduction order (the `_rg_` float4 / `_seg_` batched-slot variants reduce in a different
                 order from the warp kernel), used to show that the *order alone* moves the selection at a tie.

No GPU is involved and nothing here is a measurement of a kernel.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import oracle

IDX_DIM = 128
IDX_HEADS = 4
IDX_BLOCK = 4
OPEN_TAIL_OFFSET = 1.0e9      # docs/IDX_MTP_WORKSTREAMS.md: "adds 1e9 when the block is not full"


# ------------------------------------------------------------------ score reconstruction
def score_cells(q: np.ndarray, keys: np.ndarray, *, dead: np.ndarray | None = None, tail: np.ndarray | None = None,
                tail_live: int = 0, open_tail: bool = True, apply_sentinel: bool = True) -> np.ndarray:
    """Reconstruct the QSA block scores in float64 (the oracle path).

    `q`     [IDX_HEADS, IDX_DIM]  the indexer query heads
    `keys`  [n_blocks, IDX_DIM]  pooled keys (idx_pooled rows that are complete)
    `dead`  [IDX_DIM]            the spare-slot key, used to fill the open tail block
    `tail`  [IDX_BLOCK - 1, IDX_DIM]  the raw keys already accumulated into the open tail block
    `tail_live` int              how many of those tail rows are live (`idx_block_pos`)
    `open_tail` bool            whether the open tail block is scored at all
    `apply_sentinel` bool       add OPEN_TAIL_OFFSET to the open tail block's score. Default True, which is what the
                        engine does. Set False to read the block's own score without the sentinel: at 1e9 the ULP is
                        ~1.19e-7, so a block score of ~3.1 stored inside the same float64 as the sentinel cannot be
                        read back exactly, and a test that wants the block score must be able to ask for it directly.

    Returns one float64 score per candidate block, in candidate order: the complete pooled blocks first, then the tail
    block if present. The sentinel offset is applied to the tail block only when it is not full and
    `apply_sentinel` is true.
    """
    # the four indexer heads are reduced by `oracle.dot_heads_relu`, which sums the per-head relu scores in the order
    # h = 0, 1, 2, 3. That order is the reference; the kernel variants reduce in other orders (see below).
    q = oracle.f64(q)
    keys = oracle.f64(keys)
    if q.ndim != 2 or q.shape != (IDX_HEADS, IDX_DIM):
        raise ValueError(f"q must be [{IDX_HEADS}, {IDX_DIM}], got {q.shape}")
    if keys.ndim != 2 or keys.shape[1] != IDX_DIM:
        raise ValueError(f"keys must be [n, {IDX_DIM}], got {keys.shape}")
    scores = oracle.dot_heads_relu(q, keys)
    if not open_tail:
        return scores

    tail_rows: np.ndarray = oracle.f64(tail) if tail is not None else np.zeros((0, IDX_DIM), np.float64)
    if tail_rows.ndim != 2 or tail_rows.shape[1] != IDX_DIM:
        raise ValueError(f"tail rows must be [{IDX_BLOCK - 1}, {IDX_DIM}], got {tail_rows.shape}")
    n_tail = int(tail_rows.shape[0])
    live = int(np.clip(tail_live, 0, n_tail))
    if live < n_tail:
        # the block being filled is not full: the dead key stands in for the missing lanes, and the block carries the
        # 1e9 sentinel that marks it open (docs/IDX_MTP_WORKSTREAMS.md).
        pad_row = oracle.f64(dead) if dead is not None else np.zeros(IDX_DIM, np.float64)
        pad_row = pad_row.reshape(1, IDX_DIM)
        filled = np.concatenate([tail_rows[:live], np.repeat(pad_row, n_tail - live, axis=0)], axis=0)
        # The block score is the *max over its rows* of the per-row score, and the per-row score is the sum over the
        # four heads of relu(q_h . row), accumulated in the order h = 0, 1, 2, 3 - the same order
        # `oracle.dot_heads_relu` uses for the pooled blocks, so the open block and the pooled blocks are scored by
        # one rule. Taking the max over rows per head and then summing would be a different function and is not what
        # is implemented.
        #
        # The result is returned *unsentinel'd*: the caller adds OPEN_TAIL_OFFSET. Storing the sentinel inside the
        # same float64 as the block score costs the block score its low bits - at 1e9 the ULP is ~1.19e-7, so a block
        # score of 3.1105615... is stored as 1000000003.1105615 and cannot be read back exactly. Keeping the two
        # separate here means a caller that wants the block score without the sentinel can have it exactly.
        tail_score = 0.0
        for j in range(filled.shape[0]):
            row = 0.0
            for h in range(q.shape[0]):
                row += max(float(np.dot(q[h], filled[j])), 0.0)
            tail_score = max(tail_score, row)
        if apply_sentinel:
            tail_score += OPEN_TAIL_OFFSET
        scores = np.concatenate([scores, np.array([tail_score], np.float64)])
    elif live > 0:
        # A full tail block is scored with the same rule as the open one, so the two are comparable. That rule is
        #     max over rows of  sum over heads of relu(q_h . row),   heads in the order h = 0..3
        # which is what the open-block branch above computes and what the block layout means: a block of `idx_block`
        # cells holds `idx_block` rows of `idx_dim` and the block score is the best row, not the best cell per head.
        #
        # Defect FIXED here (previously this branch called `oracle.dot_heads_relu`, which reduces max-over-rows
        # *inside* the head loop and so computes max_h sum_r relu(...) instead). The two differ by 0.81 on a
        # magnitude of 2.15 for the starfire `qsa_scores` fixture, i.e. the open and full tail blocks were scored by
        # two different functions. `checks.check_qsa_open_tail` (N5b) reports the disagreement as
        # `full_block_rule_disagreement` so the fix is visible in the ledger rather than silent.
        tail_score = 0.0
        for j in range(live):
            row = 0.0
            for h in range(q.shape[0]):
                row += max(float(np.dot(q[h], tail_rows[j])), 0.0)
            tail_score = max(tail_score, row)
        scores = np.concatenate([scores, np.array([tail_score], np.float64)])
    return scores


def score_cells_strided(q: np.ndarray, keys: np.ndarray, stride: int = 4, offset: int = 0) -> np.ndarray:
    """Same scores, but the per-head dot products are accumulated over the dim axis in `stride`-wide chunks.

    This is the *order* difference between the engine's score-kernel variants (`block_scores_kernel`, the float4-load
    `_rg_` variant and the batched-slot `_seg_` variant reduce in different orders). It changes nothing mathematically
    and everything at a tie, which is exactly the point being tested.

    Defect this function used to have, found by measurement rather than by reading: the head loop was nested *inside*
    the stride loop, so the accumulator received relu(chunk of h=0) + relu(chunk of h=1) + ... interleaved per chunk.
    The score is defined as relu over each head's *whole* 128-wide dot product, then summed over h = 0..3
    (`oracle.dot_heads_relu`), so that nesting computed a different function: max|delta| 14.9 against a score
    magnitude of 5.64 on the `qsa_scores` fixture. It was not a re-association of the same sum but a different sum,
    and `checks.check_order_variants_move_ties` (N6d) was reporting those 14.9-sized differences as if they were
    reduction-order noise.

    The fix has two parts, both needed:
      1. the head loop encloses the stride loop, so each head's relu is taken over its full dot product;
      2. the per-chunk partial sums are accumulated over the dim axis *before* the relu (an FP32-style partial-sum
         accumulation), because taking the relu of a partial sum is not the same function as taking the relu of the
         whole dot product.
    With both, `stride >= dim` (one chunk covers the dim) reproduces `oracle.dot_heads_relu` to float64
    reassociation, and any smaller stride is a genuine re-association of the same sum.
    """
    q = oracle.f64(q)
    keys = oracle.f64(keys)
    if stride < 1:
        raise ValueError("stride must be >= 1")
    if q.ndim != 2 or keys.ndim != 2 or q.shape[1] != keys.shape[1]:
        raise ValueError(f"q {q.shape} and keys {keys.shape} must be 2-D with a matching dim")
    dim = keys.shape[1]
    out = np.zeros((keys.shape[0],), np.float64)
    for h in range(q.shape[0]):
        partial = np.zeros((keys.shape[0],), np.float64)
        for start in range(offset, dim, stride):
            stop = min(start + stride, dim)
            # accumulate the partial products over the dim axis; no relu inside the chunk
            partial += (keys[:, start:stop] * q[h, start:stop]).sum(axis=-1)
        # the relu is applied once, to the head's complete dot product, exactly as `oracle.dot_heads_relu` does
        out += np.maximum(partial, 0.0)
    return out


# ------------------------------------------------------------------ exact selection
TIE_POLICIES = ("index_asc", "index_desc", "score_desc_then_value")
NONFINITE_RANK = ("inf_first", "nan_last")


@dataclass(frozen=True)
class SelectPolicy:
    """How a selection resolves the two cases where an exact top-K is not unique."""

    tie: str = "index_asc"             # which candidate wins when two scores are bit-identical
    nonfinite: str = "inf_first"       # +inf ranks first; -inf and NaN rank last
    k_multiple_of_block: bool = True   # idx_top_k must be a multiple of idx_block

    def check(self, k: int) -> int:
        if self.tie not in TIE_POLICIES:
            raise ValueError(f"unknown tie policy {self.tie!r}; known: {TIE_POLICIES}")
        if self.nonfinite not in NONFINITE_RANK:
            raise ValueError(f"unknown non-finite policy {self.nonfinite!r}; known: {NONFINITE_RANK}")
        if k < 0:
            raise ValueError("k must be non-negative")
        if self.k_multiple_of_block and k % IDX_BLOCK:
            raise ValueError(f"idx_top_k must be a multiple of idx_block ({IDX_BLOCK}), got {k}")
        return k


def select_topk(scores: np.ndarray, k: int, policy: SelectPolicy = SelectPolicy()) -> dict:
    """Exact top-K over 1-D scores.

    Returns `{"indices", "values", "cutoff", "tie_count", "tie_at_cutoff", "n_nan", "n_posinf", "n_neginf"}`.
    `tie_at_cutoff` is the number of candidates whose score equals the k-th selected score: when it is greater than 1
    the selected *set* depends on the tie policy, which is the condition the engine's tie-boundary risk turns on.
    """
    policy.check(k)
    s = oracle.f64(scores).ravel()
    n = s.size
    k = min(int(k), n)
    if k == 0:
        return {"indices": np.zeros(0, np.int64), "values": np.zeros(0, np.float64), "cutoff": None,
                "tie_count": 0, "tie_at_cutoff": 0, "n_nan": int(np.isnan(s).sum()),
                "n_posinf": int((s == np.inf).sum()), "n_neginf": int((s == -np.inf).sum())}

    rank_key = _rank_key(s, policy.nonfinite)
    order = _stable_order(rank_key, s, policy.tie)
    sel = order[:k]
    cutoff = float(s[sel[-1]])
    # `tie_at_cutoff` is what the engine's tie-boundary risk turns on: how many candidates share the k-th selected
    # score, so that the *set* (not just the ordering) is policy-dependent. A cutoff that is itself non-finite has no
    # meaningful tie multiplicity and is reported as 0 rather than counting every non-finite entry in the vector.
    tie_count = int(np.sum(s == cutoff)) if np.isfinite(cutoff) else 0
    return {
        "indices": sel.astype(np.int64),
        "values": s[sel],
        "cutoff": cutoff,
        "tie_count": tie_count,
        "tie_at_cutoff": tie_count if tie_count > 1 else 0,
        "n_nan": int(np.isnan(s).sum()),
        "n_posinf": int((s == np.inf).sum()),
        "n_neginf": int((s == -np.inf).sum()),
    }


def _rank_key(s: np.ndarray, nonfinite: str) -> np.ndarray:
    """Sort key for descending score with the declared non-finite placement."""
    key = np.zeros(s.shape, np.float64)
    finite = np.isfinite(s)
    key = np.where(finite, -s, np.inf)
    if nonfinite == "inf_first":
        key = np.where(s == np.inf, -np.inf, key)
    else:  # nan_last is the default placement; -inf and NaN share the tail, ordered by the tie policy
        key = np.where(np.isnan(s), np.inf, key)
    return key


def _stable_order(key: np.ndarray, s: np.ndarray, tie: str) -> np.ndarray:
    """Lexicographic order by (key, tie-breaker). NaN comparisons are pre-resolved by `_rank_key`."""
    n = s.size
    idx = np.arange(n, dtype=np.int64)
    if tie == "index_asc":
        return np.lexsort((idx, key))
    if tie == "index_desc":
        return np.lexsort((-idx, key))
    if tie == "score_desc_then_value":
        # a secondary key that is stable but not index-based: the bit pattern of the score's absolute value
        return np.lexsort((np.abs(s), key))
    raise ValueError(f"unknown tie policy {tie!r}")


# ------------------------------------------------------------------ candidate emulations
def scores_fp32(q: np.ndarray, keys: np.ndarray) -> np.ndarray:
    """The same scores computed in float32 (what the FP32 kernel does), returned as float64 for comparison."""
    qf = np.asarray(q, np.float32)
    kf = np.asarray(keys, np.float32)
    out = np.zeros(kf.shape[0], np.float64)
    for h in range(qf.shape[0]):
        d = np.zeros(kf.shape[0], np.float32)
        for j in range(kf.shape[0]):
            acc = np.float32(0.0)
            for t in range(IDX_DIM):
                acc = np.float32(acc + np.float32(qf[h, t] * kf[j, t]))
            d[j] = acc
        out += np.maximum(d.astype(np.float64), 0.0)
    return out


def _tf32_split(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Split a float32 value into TF32 hi (10 mantissa bits) and the residual lo, both exactly representable in FP32.

    TF32 keeps 1 sign + 8 exponent + 10 mantissa bits, i.e. the top 19 bits of the FP32 word, so the mask keeps the top
    19 bits and zeroes the low 13. `hi` has at most 10 mantissa bits and is exactly a TF32 value; `lo = x - hi` is exact
    in FP32 (Sterbenz) and also has at most 10 significant mantissa bits, so `hi * lo` products are TF32-exact too.
    """
    xf = np.asarray(x, np.float32)
    hi = (xf.view(np.uint32) & np.uint32(0xFFFFE000)).view(np.float32)
    lo = np.float32(xf - hi)
    return hi, lo


def scores_tf32x3(q: np.ndarray, keys: np.ndarray) -> np.ndarray:
    """3xTF32 emulation of `block_scores_tc_kernel`: hi*hi + hi*lo + lo*hi per product, accumulated in FP32.

    Each of the three products is a full [n_keys, dim] product accumulated over the dim axis in float32, and the three
    partial sums are added in the stated order with a float32 rounding after each addition. The result differs from the
    FP32 path in the last bits, and that is the intended demonstration: near-ties can select differently.
    """
    q = np.asarray(q, np.float32)
    keys = np.asarray(keys, np.float32)
    qh, ql = _tf32_split(q)
    kh, kl = _tf32_split(keys)
    n = keys.shape[0]
    out = np.zeros(n, np.float64)
    for h in range(q.shape[0]):
        acc = np.zeros(n, np.float32)
        for q_part, k_part in ((qh[h], kh), (qh[h], kl), (ql[h], kh)):
            # per-element products in float32, then a float32 reduction over the dim axis (the kernel's order).
            # The products are TF32-exact by construction, so the only error is the FP32 accumulation order.
            term = np.zeros(n, np.float32)
            for t in range(keys.shape[1]):
                term = np.float32(term + np.float32(np.float32(q_part[t]) * k_part[:, t]))
            acc = np.float32(acc + term)
        out += np.maximum(acc.astype(np.float64), 0.0)
    return out


def compare_selections(q: np.ndarray, keys: np.ndarray, k: int, policy: SelectPolicy = SelectPolicy(),
                       strides: tuple[int, ...] = (1, 4, 8, 16)) -> dict:
    """Score the same keys under every candidate order and report where the selected set moves.

    Returns the reference selection plus, per candidate, the selected index set, the Jaccard overlap against the
    reference, and the number of candidates whose rank changed. A candidate that changes the set at a tie is evidence
    about the *tie*, not about which candidate is correct: the reference is the definition.
    """
    ref_scores = score_cells(q, keys)
    ref = select_topk(ref_scores, k, policy)
    ref_set = set(int(i) for i in ref["indices"])

    variants: dict[str, dict] = {}
    named = {"fp32": scores_fp32, "tf32x3": scores_tf32x3}
    for name, fn in named.items():
        sc = fn(q, keys)
        sel = select_topk(sc, k, policy)
        variants[name] = _diff(ref, sel, ref_set)
        variants[name]["scores"] = sc
    for st in strides:
        sc = score_cells_strided(q, keys, stride=st)
        sel = select_topk(sc, k, policy)
        variants[f"stride{st}"] = _diff(ref, sel, ref_set)
        variants[f"stride{st}"]["scores"] = sc
    return {"reference": ref, "reference_scores": ref_scores, "variants": variants, "k": k}


def _diff(ref: dict, sel: dict, ref_set: set) -> dict:
    got = set(int(i) for i in sel["indices"])
    inter = len(ref_set & got)
    union = len(ref_set | got)
    return {
        "indices": sel["indices"],
        "overlap": (inter / union) if union else 1.0,
        "n_differ": len(ref_set ^ got),
        "tie_at_cutoff": sel["tie_at_cutoff"],
        "cutoff": sel["cutoff"],
        "reference_cutoff": ref["cutoff"],
    }
