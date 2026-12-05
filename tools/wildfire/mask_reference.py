#!/usr/bin/env python3
"""numpy reference of the windowed causal attention mask (defect D5), written from src/kernels/cuda/gqa_attn.cu at bd262913. CPU only.

Source (row_hi / row_lo / row_vis, `struct Range`):
  row t of a window sees positions [lo_t, hi_t)
    hi_t = pos0 + t + 1                        when causal, else `hi` (pos0 + hi when pos0 is read from the device)
    lo_t = max(min_pos, pos0 + (0 if block else t) - window + 1)   when window > 0, else 0
  and the host `gqa_window_attn_segs` sets  causal = g.causal,  block = g.block && !g.causal  (53aa09a6 had causal = 0, block = g.block),
  the cache base chunk = max(min_pos, pos0 - window + 1) / CHUNK (so the first chunk holds row 0's first visible cell).
`brute_force` states the same rule from the definition (a query at position q sees key p iff max(min_pos, q - window + 1) <= p <= q),
so a drift of either side shows in the tests. Evidence class: source-derived (a model of what the source says, not a run of the kernel)."""
import numpy as np

CHUNK = 32


def row_lo(pos0, t, window, min_pos=0, block=False):
    return max(min_pos, pos0 + (0 if block else t) - window + 1) if window > 0 else 0


def row_hi(pos0, t, causal=True, hi=0):
    return pos0 + t + 1 if causal else hi


def visibility(pos0, T, window, n_positions, min_pos=0, causal=True, block=False, hi=0):
    """bool [T, n_positions]: key position p visible to row t, by the kernel's range rule."""
    pos = np.arange(n_positions)[None, :]
    lo = np.array([row_lo(pos0, t, window, min_pos, block) for t in range(T)])[:, None]
    hi_t = np.array([row_hi(pos0, t, causal, hi) for t in range(T)])[:, None]
    return (pos >= lo) & (pos < hi_t)


def brute_force(pos0, T, window, n_positions, min_pos=0):
    """The causal sliding window from its definition (block = False)."""
    out = np.zeros((T, n_positions), bool)
    for t in range(T):
        q = pos0 + t
        for p in range(n_positions):
            out[t, p] = p <= q and p >= min_pos and (window <= 0 or p > q - window)
    return out


def base_chunk(pos0, window, min_pos=0):
    """The first cache chunk the host passes (`r.base`): holds row 0's first visible position, and no row needs an earlier one."""
    lo = max(min_pos, pos0 - window + 1) if window > 0 else 0
    return lo // CHUNK


def softmax_attend(q, k, v, mask):
    """Single-head attention under a visibility mask [T, P]; used to show that a leaked future key changes the output."""
    s = (q @ k.T) / np.sqrt(q.shape[1])
    s = np.where(mask, s, -np.inf)
    w = np.exp(s - s.max(axis=1, keepdims=True))
    w = w / w.sum(axis=1, keepdims=True)
    return w @ v
