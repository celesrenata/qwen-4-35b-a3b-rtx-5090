#!/usr/bin/env python3
"""CPU model of the verify-window width under prompt lookup (docs/SPECTRE_PROMPT_LOOKUP.md). Nothing here is measured on a GPU.

A window of width T carries T-1 drafts. Draft i is accepted with conditional probability q_i given drafts 1..i-1 were; the verifier
always adds one token, so a window commits a+1 tokens (load/decode.cpp:305-312) and
    P(a = k) = q_1...q_k (1 - q_{k+1})   for k < T-1,      P(a = T-1) = q_1...q_{T-1}
    E[committed](T) = 1 + sum_{k=1}^{T-1} q_1...q_k
Throughput of a width is E[committed](T) / cost(T). The cost of a verification call is a FREE parameter: the control engine's own policy
uses the prior shape of src/spec/draft_policy.cpp (`PRIOR_SHAPE`) until it has measured, and in generate mode it never measures
(`DraftPolicy(o.spec, 0.03, false)`, load/decode.cpp:236). The baseline harness measures the real cost per width; feed it in with
`cost = {T: ms}`. Wider is not assumed faster: `widening_pays` compares the relative gain with the relative cost increase.
    python3 tools/wildfire/verify_width_model.py --drafter-q 0.92 --lookup-q 0.9 --lookup-share 0.2 --cost-slope 0.35
"""
from __future__ import annotations
import argparse
import json
import sys

# kShape in src/spec/draft_policy.cpp: cost of a window of T tokens relative to one token, index = T (entry 0 unused)
PRIOR_SHAPE = [0.0, 1.0, 1.35, 1.7, 2.05, 2.45, 2.85, 3.25, 3.6, 3.95, 4.3, 4.65, 5.0, 5.35, 5.7, 6.05, 6.4]


def width_distribution(q: list[float]) -> list[float]:
    """P(a = k), k = 0..len(q), for a window with len(q) drafts and per-position conditional acceptance q."""
    out, run = [], 1.0
    for qi in q:
        out.append(run * (1.0 - qi))
        run *= qi
    out.append(run)
    return out


def expected_committed(q: list[float]) -> float:
    e, run = 1.0, 1.0
    for qi in q:
        run *= qi
        e += run
    return e


def constant_q(rate: float, drafts: int) -> list[float]:
    return [rate] * drafts


def fit_q(windows: list[tuple[int, int]]) -> float | None:
    """Maximum-likelihood constant conditional acceptance from (T, accepted) pairs: every window contributes `a` accepted drafts and
    one rejection unless all its T-1 drafts were accepted. None without any draft."""
    ok = sum(a for t, a in windows if t > 1)
    fail = sum(1 for t, a in windows if t > 1 and a < t - 1)
    return ok / (ok + fail) if ok + fail else None


def shape_cost(t: int, slope: float | None = None) -> float:
    """Relative cost of a width: the engine's prior shape, or 1 + slope*(T-1) when a measured marginal-row slope is supplied."""
    if slope is not None:
        return 1.0 + slope * (t - 1)
    return PRIOR_SHAPE[t] if t < len(PRIOR_SHAPE) else PRIOR_SHAPE[-1] + 0.35 * (t - len(PRIOR_SHAPE) + 1)


def widening_pays(q: list[float], t: int, cost) -> dict:
    """Does going from width t to t+1 raise committed tokens per unit cost? q must have at least t entries."""
    e0, e1 = expected_committed(q[:t - 1]), expected_committed(q[:t])
    c0, c1 = cost(t), cost(t + 1)
    return {"t": t, "gain_pct": 100 * (e1 / e0 - 1), "cost_increase_pct": 100 * (c1 / c0 - 1), "pays": e1 / c1 > e0 / c0}


def mixture(drafter_t: int, drafter_q: float, lookup_t: int, lookup_q: float, lookup_share: float, cost) -> dict:
    """A run of verification calls of which `lookup_share` take a lookup window of width lookup_t (the policy's pick) and the rest the
    drafter's window of width drafter_t. Returns the effective width distribution, committed tokens per call, and per unit cost."""
    if not 0.0 <= lookup_share <= 1.0:
        raise ValueError("lookup_share must be in [0, 1]")
    dist = {t: 0.0 for t in (drafter_t, lookup_t)}
    dist[drafter_t] += 1.0 - lookup_share
    dist[lookup_t] += lookup_share
    e_d = expected_committed(constant_q(drafter_q, drafter_t - 1))
    e_l = expected_committed(constant_q(lookup_q, lookup_t - 1))
    committed = (1.0 - lookup_share) * e_d + lookup_share * e_l
    mean_cost = (1.0 - lookup_share) * cost(drafter_t) + lookup_share * cost(lookup_t)
    base_rate = e_d / cost(drafter_t)
    return {"width_distribution": {t: p for t, p in sorted(dist.items()) if p > 0}, "mean_width": sum(t * p for t, p in dist.items()),
            "committed_per_call": committed, "committed_per_cost": committed / mean_cost, "drafter_only_committed_per_cost": base_rate,
            "relative_to_drafter_only": committed / mean_cost / base_rate}


def lookup_breakeven_q(drafter_t: int, drafter_q: float, lookup_t: int, cost) -> float | None:
    """Smallest lookup acceptance for which a lookup window of width lookup_t beats the drafter's window per unit cost (bisection)."""
    base = expected_committed(constant_q(drafter_q, drafter_t - 1)) / cost(drafter_t)
    lo, hi = 0.0, 1.0
    if expected_committed(constant_q(hi, lookup_t - 1)) / cost(lookup_t) <= base:
        return None
    for _ in range(60):
        mid = (lo + hi) / 2
        if expected_committed(constant_q(mid, lookup_t - 1)) / cost(lookup_t) > base:
            hi = mid
        else:
            lo = mid
    return hi


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--drafter-t", type=int, default=2, help="the MTP window (--spec 2)")
    ap.add_argument("--lookup-t", type=int, default=4, help="the widest lookup window (the verifier width after widening)")
    ap.add_argument("--drafter-q", type=float, required=True)
    ap.add_argument("--lookup-q", type=float, required=True)
    ap.add_argument("--lookup-share", type=float, required=True)
    ap.add_argument("--cost-slope", type=float, help="measured marginal cost of one more row relative to a 1-token window; default: the engine's prior shape")
    a = ap.parse_args(argv)
    cost = lambda t: shape_cost(t, a.cost_slope)  # noqa: E731
    res = mixture(a.drafter_t, a.drafter_q, a.lookup_t, a.lookup_q, a.lookup_share, cost)
    res["lookup_breakeven_q"] = lookup_breakeven_q(a.drafter_t, a.drafter_q, a.lookup_t, cost)
    print(json.dumps(res, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
