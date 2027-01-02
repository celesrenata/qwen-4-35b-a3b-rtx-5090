"""GDN (gated delta net) recurrent state: incremental step vs full scan, and chunk-boundary commit (CPU only).

Provenance - read this before using the numbers
-----------------------------------------------
The repository states the GDN *shape* and the *kernel structure* but not the recurrence's arithmetic. What is in-tree:

  * shape (`docs/ARCHITECTURE.md`, `tools/quantize/kv_alloc.py`): 30 GDN layers; 16 key heads x 128, 32 value heads x
    128; `in_proj_qkv` 8192x2048, `in_proj_z` 4096x2048, `in_proj_a`/`in_proj_b` 32x2048, conv1d 8192 ch x k4,
    `out_proj` 2048x4096; state FP32 (`tools/quantize/kv_profiles.py` `GDN_STATE_FORMAT = "fp32"`).
  * state bytes (`tools/quantize/kv_alloc.py` `GDN_RECURRENCE`, `GDN_CONV`): `SSM_STATE * SSM_V_HEADS * SSM_STATE * 4`
    = 128 * 32 * 128 * 4 = 2 MiB per layer, plus `8192 * (4 - 1) * 4` = 96 KiB of conv state; 30 layers = 62.8125 MiB.
  * kernel structure (`docs/SM120_BASELINE.md`, `docs/overclock/OC02_OC03_OC04_KERNELS_AND_IDLE.md`): the mid chain runs
    "the causal conv with SiLU and the q/k L2 norms", "the alpha/beta gates", "the FP32 delta-rule recurrence
    (S=128, 16 key heads / 32 value heads), via TMA", "the gated norm and the output projection"; the gate math is
    softplus and sigmoid; the state update is sequential (CUDA-core FFMA, not Tensor Core).

What is NOT in the repository: the exact gate parameterisation (which projection feeds softplus vs sigmoid, whether the
decay is `exp(a)` or `sigmoid(a)`), the normalisation placement, and the chunked (WY / UT-transform) form used by
`gdn_chunk_kernel`. The recurrence below is therefore a **derived model** of the standard gated delta rule, labelled
`DERIVED` in every result it produces. It is written so that the two properties this harness has to prove hold for any
gated delta rule:

  P1  incremental step == full scan   (the recurrence is a fold; re-associating it must not change the result beyond
                                        the arithmetic precision in use)
  P2  chunk-boundary commit           (scanning in chunks and committing at the boundary gives the same state as one
                                        scan, for every chunk length - this is the S1-09 property,
                                        `tools/phoenix/gen_stage1_plan.py` cell S1-09 "GDN recurrent state handling")

Integration contract (what the engine source must confirm before these numbers are used as anything but a model)
----------------------------------------------------------------------------------------------------------------
  * `src/models/qwen4exp/kernels/verify_kernels_gdn.cuh` and `gdn_window.cu` - the per-step update: the exact gate
    functions, the decay form, and whether beta is applied before or after the delta.
  * `src/models/qwen4exp/kernels/mid_chain.cu` - the fused decode path's reduction order across the 128-wide state.
  * `src/models/qwen4exp/decode/verify/record_gdn.cpp` - which path runs when (`mid_chain` vs `dense_tc_pair` +
    `dec_gdn_rec`), which decides the reduction order and therefore the bits.
Until those are read, no result of this module may be quoted as engine behaviour.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from . import oracle

# ---- geometry, transcribed from tools/quantize/kv_alloc.py (not invented here)
SSM_STATE = 128             # key-head state dim; also the value-head state dim in this shape
SSM_K_HEADS = 16
SSM_V_HEADS = 32
SSM_CONV_CHANNELS = 8192
SSM_D_CONV = 4
N_GDN_LAYERS = 30

GDN_RECURRENCE_BYTES_PER_LAYER = SSM_STATE * SSM_V_HEADS * SSM_STATE * 4          # 2 MiB
GDN_CONV_BYTES_PER_LAYER = SSM_CONV_CHANNELS * (SSM_D_CONV - 1) * 4               # 96 KiB
GDN_BYTES_PER_LAYER = GDN_RECURRENCE_BYTES_PER_LAYER + GDN_CONV_BYTES_PER_LAYER


# ------------------------------------------------------------------ derived recurrence
@dataclass(frozen=True)
class GdnConfig:
    """The derived model's parameters. Every field is named so a reader can point at the line that would confirm it."""

    k_heads: int = SSM_K_HEADS
    v_heads: int = SSM_V_HEADS
    state_dim: int = SSM_STATE
    decay: str = "exp_softplus"       # "exp_softplus": alpha = exp(-softplus(a)); "sigmoid": alpha = sigmoid(a)
    delta_form: str = "delta_rule"    # "delta_rule": S <- alpha*S + beta * k (v - alpha k^T S) / (1 + beta |k|^2)
    norm: str = "l2_per_head"         # q and k are L2-normalised per head before use (docs/overclock/OC02...)
    provenance: str = field(default="DERIVED", compare=False)

    def as_dict(self) -> dict:
        return {"k_heads": self.k_heads, "v_heads": self.v_heads, "state_dim": self.state_dim, "decay": self.decay,
                "delta_form": self.delta_form, "norm": self.norm, "provenance": self.provenance}


def softplus(x: np.ndarray) -> np.ndarray:
    """Numerically stable softplus, float64."""
    x = oracle.f64(x)
    return np.where(x > 30, x, np.log1p(np.exp(np.minimum(x, 30.0))))


def sigmoid(x: np.ndarray) -> np.ndarray:
    """Numerically stable sigmoid, float64.

    `np.where` evaluates *both* branches, so the classic two-branch form
    `np.where(x >= 0, 1/(1+exp(-x)), exp(x)/(1+exp(x)))` still computes `exp(-x)` for x = +1e4 and raises
    "overflow encountered in exp" - which aborts under `-W error` and pollutes the log otherwise. The returned values
    are unaffected, but a harness that trips a warning on every call is not one worth running. Both exponential
    arguments here are clamped to non-positive before `np.exp` sees them, so neither branch can overflow.
    """
    x = oracle.f64(x)
    e_neg = np.exp(-np.maximum(x, 0.0))     # exp(-max(x,0)) in (0, 1]: the x >= 0 branch
    e_pos = np.exp(np.minimum(x, 0.0))      # exp(min(x,0)) in (0, 1]: the x < 0 branch
    return np.where(x >= 0, 1.0 / (1.0 + e_neg), e_pos / (1.0 + e_pos))


def l2_normalize(x: np.ndarray, eps: float = 1e-6) -> np.ndarray:
    """Per-row L2 normalisation with the engine's convention of a small epsilon under the root."""
    x = oracle.f64(x)
    n = np.sqrt((x * x).sum(axis=-1, keepdims=True) + eps)
    return x / n


def decode_gates(a: np.ndarray, b: np.ndarray, cfg: GdnConfig) -> tuple[np.ndarray, np.ndarray]:
    """alpha (decay in [0,1]) and beta (delta strength) from the two gate projections.

    `a` feeds the decay, `b` the delta strength. With `decay="exp_softplus"` the decay is exp(-softplus(a)), which is in
    (0, 1) for every finite a and tends to 1 as a -> -inf; with `decay="sigmoid"` it is sigmoid(a). Both are declared
    here so the model can be switched when the engine source is read.
    """
    a, b = oracle.f64(a), oracle.f64(b)
    alpha = np.exp(-softplus(a)) if cfg.decay == "exp_softplus" else sigmoid(a)
    if cfg.decay not in ("exp_softplus", "sigmoid"):
        raise ValueError(f"unknown decay {cfg.decay!r}")
    beta = sigmoid(b)
    return alpha, beta


def g_of(cfg: "GdnConfig") -> int:
    """How many value heads share one key head's state. Declared, not derived: `v_heads // k_heads`."""
    return cfg.v_heads // cfg.k_heads


# ------------------------------------------------------------------ the state step
def state_step(S: np.ndarray, q: np.ndarray, k: np.ndarray, v: np.ndarray, alpha: np.ndarray, beta: np.ndarray,
               cfg: GdnConfig = GdnConfig(), dtype=np.float64) -> np.ndarray:
    """One incremental gated-delta step, in `dtype` (default float64 = the oracle; float32 = the engine's state).

    S is [k_heads, state_dim, state_dim] with S[h] the h-th key head's state, shared across value heads by the
    head grouping (v_heads // k_heads value heads read each key head's state; the grouping is declared, not derived).
    The update is the gated delta rule. Written out, for key head h with gain b = beta[h] and decay a = alpha[h]:

        denom = 1 + b * (k . k)
        pred  = a * (S[h] @ k)                       the decayed prediction along the key direction
        resid = v_g - pred                           the value-head residual, g the value head sharing this key head
        S'[h] = a * S[h] + (b / denom) * outer(k, resid)

    Two properties of this form are load-bearing and are the ones the checks in `checks.py` assert:

    * Projecting both sides onto k gives the scalar identity
          k^T S'[h] k = a * (k^T S[h] k) + (b / denom) * (k . v_g - a * (k^T S[h] k)),
      so the k-direction component moves toward k . v_g at the rate b / (1 + b |k|^2) - a contraction in the key
      direction. With a normalised k (|k| = 1 after `l2_normalize`) the denominator is exactly (1 + b).
    * The identity holds per key head, with no cross-head mixing: value head h*g + gi reads key head h only.

    The state is read and written as a [state_dim, state_dim] matrix per key head; `S @ k` is the prediction and
    `outer(k, resid)` the rank-one correction, so the state is symmetric-preserving only if S started symmetric.
    Nothing here assumes that, and no check does either.
    """
    S = np.asarray(S, dtype)
    q = np.asarray(q, dtype)
    k = np.asarray(k, dtype)
    v = np.asarray(v, dtype)
    alpha = np.asarray(alpha, dtype)
    beta = np.asarray(beta, dtype)
    if S.shape != (cfg.k_heads, cfg.state_dim, cfg.state_dim):
        raise ValueError(f"S must be [{cfg.k_heads}, {cfg.state_dim}, {cfg.state_dim}], got {S.shape}")
    if cfg.delta_form != "delta_rule":
        raise ValueError(f"unknown delta form {cfg.delta_form!r}")
    if k.shape != (cfg.k_heads, cfg.state_dim):
        raise ValueError(f"k must be [{cfg.k_heads}, {cfg.state_dim}], got {k.shape}")
    if v.shape != (cfg.v_heads, cfg.state_dim):
        raise ValueError(f"v must be [{cfg.v_heads}, {cfg.state_dim}], got {v.shape}")
    if alpha.shape != (cfg.k_heads,) or beta.shape != (cfg.k_heads,):
        raise ValueError(f"alpha/beta must be [{cfg.k_heads}], got {alpha.shape} / {beta.shape}")

    if g_of(cfg) * cfg.k_heads != cfg.v_heads:
        raise ValueError(f"v_heads {cfg.v_heads} is not a multiple of k_heads {cfg.k_heads}")
    # Every value head that shares a key head produces its own candidate state, so the update is computed per
    # (key head, value head) pair and then combined. Writing `out[h]` inside the value-head loop would let the last
    # value head overwrite the others and silently drop g-1 of the g corrections; the accumulator below keeps one
    # running state per key head and applies each value head's correction to it in turn, which is what the recurrence
    # means when several value heads read one key head's state within a single step.
    g = g_of(cfg)
    out = np.empty_like(S)
    for h in range(cfg.k_heads):
        kk = k[h]
        a = alpha[h]
        b = beta[h]
        denom = dtype(1.0 + b * dtype(np.dot(kk, kk)))
        if denom == 0:
            raise ZeroDivisionError(f"delta denominator is zero at head {h}")
        running = np.array(S[h], dtype, copy=True)
        for gi in range(g):
            Sk = running @ kk                             # [state_dim] decayed prediction along the key direction
            resid = v[h * g + gi] - a * Sk
            running = a * running + (b / denom) * np.outer(kk, resid)
        out[h] = running
    return out


# ------------------------------------------------------------------ the two forms
def gdn_scan(state0: np.ndarray, steps: list[dict], cfg: GdnConfig = GdnConfig(), dtype=np.float64) -> np.ndarray:
    """Full scan: fold `steps` (each a dict of q/k/v/alpha/beta arrays) through `state_step`, one at a time."""
    S = np.asarray(state0, dtype).copy()
    for s in steps:
        S = state_step(S, s["q"], s["k"], s["v"], s["alpha"], s["beta"], cfg, dtype)
    return S


def gdn_scan_chunks(state0: np.ndarray, steps: list[dict], chunk: int, cfg: GdnConfig = GdnConfig(),
                    dtype=np.float64) -> tuple[np.ndarray, list[np.ndarray]]:
    """Chunked scan with a commit at every chunk boundary. Returns (final state, list of committed states).

    The committed state at a boundary is the state the engine would have to store before the next chunk can read it, so
    P2 is: for every chunk length, the final state equals `gdn_scan`'s, and the j-th commit equals the state after
    `min((j + 1) * chunk, len(steps))` steps of the single-scan trajectory.

    The commits come from the *same* `state_step` calls the single scan makes, in the same order, so the identity is
    structural rather than a coincidence of rounding. That is exactly why it is a harness check and not evidence about
    the engine: the engine's chunked path (`gdn_chunk_kernel`, WY / UT-transform form) is a different re-association
    whose reduction order is unproven until `mid_chain.cu` and `decode/verify/record_gdn.cpp` are read. What this pins
    down is the *contract* the chunked path must satisfy: it may not change the state, and it must commit once per
    chunk boundary - ceil(n / chunk) commits, no more and no fewer.
    """
    if chunk < 1:
        raise ValueError("chunk must be >= 1")
    S = np.asarray(state0, dtype).copy()
    commits = []
    for start in range(0, len(steps), chunk):
        for s in steps[start : start + chunk]:
            S = state_step(S, s["q"], s["k"], s["v"], s["alpha"], s["beta"], cfg, dtype)
        commits.append(S.copy())
    return S, commits


def gdn_scan_independent(state0: np.ndarray, steps: list[dict], seed: int = 0, cfg: GdnConfig = GdnConfig(),
                         dtype=np.float64) -> tuple[np.ndarray, dict]:
    """Full scan over an independently materialised copy of the *same ordered* steps. Returns (state, report).

    Why this exists next to `gdn_scan`: P1 says the recurrence is a fold, so how the fold is arranged must not change
    the result beyond the arithmetic in use. `gdn_scan` is literally a loop in the given order, so comparing it with
    itself proves nothing. This breaks every arrangement that is *not* part of the recurrence while keeping the data
    identical:

      * the step dicts are freshly built objects, not the fixture's;
      * each of q / k / v / alpha / beta is re-materialised into a new buffer, written through a deterministic
        byte-level scramble keyed by `seed` and then written back, so the result is bit-identical but no array is a
        view of, or aliases, the input's memory;
      * the state accumulator starts from a separately allocated copy of `state0`.

    What may NOT be changed is the order. The gated delta rule is an order-dependent recurrence - step t reads the
    state step t-1 wrote - so permuting or reversing the steps is a different computation, not a re-association. That
    is measured, not assumed: `test_reversing_the_order_changes_the_result` records rel L2 ~1.36 on the `gdn_steps`
    fixture, and `test_permuting_the_order_changes_the_result` does the same for a seeded permutation. Both are stated
    here so nobody "fixes" them by making the scan order-independent.
    """
    rng = np.random.default_rng(0xC0FFEE ^ int(seed))
    rebuilt: list[dict] = []
    n_alias_free = 0
    addrs: list[int] = []
    for pos, step in enumerate(steps):
        new: dict = {}
        for key in ("q", "k", "v", "alpha", "beta"):
            src = np.array(step[key], dtype)
            dst = np.empty_like(src)
            flat_src = np.ascontiguousarray(src.reshape(-1))
            flat_dst = dst.reshape(-1)
            # round-trip through a seeded permutation: same bytes, and the destination buffer was allocated here, so
            # nothing in `rebuilt` aliases the fixture's memory. `np.array_equal` below is the actual guarantee; the
            # `data` addresses are recorded in the report so a reader can see they differ.
            perm = rng.permutation(flat_src.size)
            flat_dst[:] = flat_src[perm][np.argsort(perm)]
            assert np.array_equal(dst, src), (pos, key)
            n_alias_free += 1
            new[key] = dst
            addrs.append(int(dst.ctypes.data))
        new["_src"] = pos
        rebuilt.append(new)
    S = np.array(state0, dtype).copy()
    addrs.append(int(S.ctypes.data))
    for step in rebuilt:
        S = state_step(S, step["q"], step["k"], step["v"], step["alpha"], step["beta"], cfg, dtype)
    return S, {"seed": int(seed), "n_arrays": n_alias_free, "n_steps": len(steps), "n_buffers": len(addrs),
               "buffer_addrs": addrs}


def gdn_scan_reversed(state0: np.ndarray, steps: list[dict], cfg: GdnConfig = GdnConfig(),
                      dtype=np.float64) -> np.ndarray:
    """Same fold over the steps in *reverse* order.

    This is NOT a re-association and must not be compared with `gdn_scan` for equality: the gated delta rule is an
    order-dependent recurrence, so reversing the sequence is a different computation. It is kept because it is the
    control that shows `gdn_scan` really is order-sensitive - if reversing the steps left the result unchanged, the
    recurrence would not be doing what the docstring of `state_step` says it does.
    """
    return gdn_scan(state0, list(reversed(steps)), cfg, dtype)
