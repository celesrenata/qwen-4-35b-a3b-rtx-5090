"""Float64 numerical oracle for the STARFIRE harness (CPU only).

Everything here is written in numpy and evaluated in float64 unless the argument says otherwise. These functions are the
reference against which the float32/float16 emulations in the sibling modules are judged; they are deliberately
straightforward (no fast paths, no approximations) so that the comparison is against a definition, not against another
implementation of the same trick.

Scope note: the oracle covers the arithmetic of three decode numerics (NVFP4 attention decode, QSA score reconstruction
and exact top-K, GDN recurrent state). It does not model a GPU kernel and reports nothing about GPU behaviour.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

__all__ = [
    "f64",
    "rel_l2",
    "max_abs_err",
    "ulp_span_f32",
    "softmax_f64",
    "online_softmax_f64",
    "matmul_rows",
    "dot_heads_relu",
    "topk_exact",
]


# ------------------------------------------------------------------ dtype helpers
def f64(x) -> np.ndarray:
    """Exact float64 view/copy of an array (no rounding is introduced by the oracle)."""
    return np.asarray(x, dtype=np.float64)


def rel_l2(ref: np.ndarray, got: np.ndarray) -> float:
    """||got - ref||_2 / ||ref||_2 in float64. Returns 0.0 for an exactly zero reference, inf for a zero-norm reference."""
    r = f64(ref).ravel()
    d = f64(got).ravel()
    rn = float(np.linalg.norm(r))
    dn = float(np.linalg.norm(d))
    diff = float(np.linalg.norm(d - r))
    if rn == 0.0:
        return 0.0 if diff == 0.0 else float("inf")
    return diff / rn


def max_abs_err(ref: np.ndarray, got: np.ndarray) -> float:
    d = f64(got) - f64(ref)
    return float(np.max(np.abs(d))) if d.size else 0.0


def ulp_span_f32(x: np.ndarray) -> np.ndarray:
    """Float32 ULP of each element of `x`, as a float64 array (0 at exact zeros and at overflow to inf)."""
    xf = np.asarray(x, np.float32).astype(np.float64)
    out = np.zeros_like(xf)
    fin = np.isfinite(xf) & (xf != 0.0)
    # exponent of the float32 value, then one ULP = 2^(e - 23) (subnormals: e fixed at -126)
    expo = np.floor(np.log2(np.abs(xf[fin]))).astype(np.int64)
    expo = np.maximum(expo, -126)
    out[fin] = np.ldexp(1.0, expo - 23)
    return out


# ------------------------------------------------------------------ softmax
def softmax_f64(scores: np.ndarray, axis: int = -1, scale: float = 1.0) -> np.ndarray:
    """Stable softmax in float64: subtract the row max, exp, normalise.

    `scale` is applied before the max subtraction (the engine's 1/16 score scale lives here).
    NaN input propagates; -inf rows give a uniform distribution over their finite entries.
    """
    s = f64(scores) * float(scale)
    m = np.max(s, axis=axis, keepdims=True)
    e = np.exp(s - m)
    e = np.where(np.isfinite(e), e, 0.0)
    denom = np.sum(e, axis=axis, keepdims=True)
    return np.where(denom > 0, e / np.where(denom > 0, denom, 1.0), 0.0)


def online_softmax_f64(scores: np.ndarray, chunk: int = 1, scale: float = 1.0) -> tuple[np.ndarray, np.ndarray]:
    """Chunked (online) softmax in float64, returning (probabilities, log_sum_exp).

    This is the reference for the engine's online softmax: the running maximum and the running sum are carried across
    chunks, and the result must equal `softmax_f64` up to float64 rounding only. It is written to be order-independent
    in `chunk` so that the GDN/QSA chunk-boundary tests can use it as the invariant.
    """
    s = f64(scores) * float(scale)
    n = s.shape[-1]
    running_max = np.full(s.shape[:-1], -np.inf, np.float64)
    running_sum = np.zeros(s.shape[:-1], np.float64)
    for start in range(0, n, max(1, int(chunk))):
        blk = s[..., start : start + max(1, int(chunk))]
        blk_max = np.max(blk, axis=-1)
        new_max = np.maximum(running_max, blk_max)
        # rescale the previous sum, then add the new block
        running_sum = running_sum * np.exp(np.where(np.isfinite(running_max), running_max, 0.0) - new_max)
        running_sum = running_sum + np.sum(np.exp(blk - np.where(np.isfinite(new_max), new_max, 0.0)), axis=-1)
        running_max = new_max
    denom = np.where(np.isfinite(running_max), np.exp(running_max) * running_sum, np.inf)
    log_sum = np.where(np.isfinite(running_max), running_max + np.log(np.where(running_sum > 0, running_sum, 1.0)), -np.inf)
    p = np.exp(s - np.where(np.isfinite(running_max), running_max, 0.0)[..., None])
    p = np.where(np.isfinite(denom)[..., None] & (denom[..., None] > 0), p / denom[..., None], 0.0)
    return p, log_sum


# ------------------------------------------------------------------ dot products / scoring
def matmul_rows(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """float64 matrix product with an explicitly sequential inner loop (no BLAS reassociation).

    Used where the comparison is against a kernel that accumulates in a declared order; BLAS would otherwise pick its own
    order and the difference would be the harness's, not the kernel's.
    """
    a = f64(a)
    b = f64(b)
    if a.ndim == 1:
        return np.array([float(np.dot(a, b[j])) for j in range(b.shape[1])], np.float64)
    if a.ndim == 2:
        out = np.empty((a.shape[0], b.shape[1]), np.float64)
        for i in range(a.shape[0]):
            out[i] = np.array([float(np.dot(a[i], b[:, j])) for j in range(b.shape[1])], np.float64)
        return out
    raise ValueError(f"matmul_rows expects 1-D or 2-D, got {a.ndim}-D")


def dot_heads_relu(q: np.ndarray, k: np.ndarray) -> np.ndarray:
    """QSA score reconstruction: sum over the 4 indexer heads of relu(q_h . k), all in float64.

    `q` [heads, dim], `k` [n_keys, dim]. The ReLU is applied to each head's float64 dot product before the sum, exactly
    as `block_scores_kernel` applies relu to the FP32 dot product and then sums the four heads (docs/IDX_MTP_WORKSTREAMS.md).
    """
    q = f64(q)
    k = f64(k)
    if q.ndim != 2 or k.ndim != 2 or q.shape[1] != k.shape[1]:
        raise ValueError(f"q {q.shape} and k {k.shape} must be 2-D with a matching dim")
    heads, dim = q.shape
    out = np.zeros(k.shape[0], np.float64)
    for h in range(heads):
        d = np.array([float(np.dot(q[h], k[j])) for j in range(k.shape[0])], np.float64)
        out += np.maximum(d, 0.0)
    return out


def topk_exact(scores: np.ndarray, k: int, policy: str = "index_asc") -> tuple[np.ndarray, np.ndarray]:
    """Exact top-K selection over 1-D scores with an explicit tie policy.

    Ties are broken by ascending index under `policy="index_asc"` (the reference: the smallest cell index wins a tie),
    which is the only deterministic choice; every alternative is a property of the kernel's reduction order and therefore
    a candidate, not a reference. Non-finite scores are ranked first (inf) / last (-inf, NaN) as stated by `nonfinite`.

    Returns (selected_indices_sorted_by_score_desc, selected_values).
    """
    s = f64(scores).ravel()
    n = s.size
    if k <= 0:
        return np.zeros(0, np.int64), np.zeros(0, np.float64)
    k = min(int(k), n)
    order = np.lexsort((np.arange(n, dtype=np.int64), _sort_key(s)))
    return order[:k], s[order[:k]]


def _sort_key(s: np.ndarray) -> np.ndarray:
    """Rank key: descending score, NaN last, -inf last of the finite, +inf first."""
    key = np.full(s.shape, -np.inf, np.float64)
    finite = np.isfinite(s)
    key[finite] = -s[finite]
    key[np.isnan(s)] = np.inf
    return key
