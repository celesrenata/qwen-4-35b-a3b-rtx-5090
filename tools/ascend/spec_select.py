#!/usr/bin/env python3
"""ASCEND-04: per-request speculation strategy selection at admission, from measured break-even models. Pure function, no I/O, no engine dependency.

Strategies: "native" (spec off), "mtp1207", "dflash2". Chosen once at admission (never switched mid-generation).
Inputs (all known at admission): uncached prompt tokens, workload type ("tool" | "code" | "text"), active sessions at admission (concurrency), expected output
tokens (max_tokens or a client history; the weakest input), the strategies resident in this process, and an explicit request-level override.

Model (every constant is a measurement, docs/nightwatch/ADAPTIVE_SPEC.md, DRAFTER_MATRIX.md, docs/ascend/ASCEND01_*.md):
  time(strategy) = priming(strategy, uncached) + output_tokens / rate(strategy, workload, concurrency)
  priming(mtp1207) = 20 us * min(uncached, 32768)  (about 0.65 s at 32K and above);  priming(dflash2) = priming(native) = 0
  rate(...) = per-session tokens/s derived from the aggregate rate at that concurrency divided by the sessions (table below).
The selector returns the strategy of least modelled time, with a switch cost of zero (no mid-generation switching) and a safety margin: a drafter
replaces native only when it is modelled at least MARGIN faster, so noise-sized differences keep the simplest strategy (native, then dflash2).
"""
from dataclasses import dataclass

STRATEGIES = ("native", "mtp1207", "dflash2")
MARGIN = 0.03   # a strategy must be modelled at least 3 percent faster than the next simpler one to be picked
PRIME_US_PER_TOKEN, PRIME_CAP_TOKENS = 20e-6, 32768

# aggregate tok/s by concurrency (1, 2, 4, 6), free text, 4K prompts: adaptive-spec2 probe (R0M-KV-MTP1207 pack, INTEGRATED engine)
AGG_TEXT = {"native": {1: 270, 2: 366, 4: 508, 6: 647}, "mtp1207": {1: 354, 2: 420, 4: 525, 6: 577}, "dflash2": {1: 398, 2: 554, 4: 733, 6: 818}}
# single-session tok/s by workload, depth 8: drafter matrix (m2) coding / reasoning / toolcall
SINGLE = {"native": {"code": 338, "text": 338, "tool": 338}, "mtp1207": {"code": 713, "text": 701, "tool": 951}, "dflash2": {"code": 916, "text": 842, "tool": 684}}


def _interp(table, c):
    ks = sorted(table)
    if c <= ks[0]: return table[ks[0]]
    if c >= ks[-1]: return table[ks[-1]]
    for lo, hi in zip(ks, ks[1:]):
        if lo <= c <= hi:
            f = (c - lo) / (hi - lo)
            return table[lo] * (1 - f) + table[hi] * f


def per_session_rate(strategy, workload, concurrency):
    """tokens/s one session gets. At concurrency 1 the drafter matrix by workload; above 1 the aggregate table by concurrency (free text), scaled by
    the matrix's workload ratio to free text for that strategy at one session (tool output ranks the drafters differently)."""
    c = max(1, concurrency)
    agg = _interp(AGG_TEXT[strategy], c) / c
    one_text = SINGLE[strategy]["text"]
    wl = SINGLE[strategy][workload] / one_text if workload in SINGLE[strategy] else 1.0
    # the workload ratio fades with concurrency: at six sessions the card is full and the drafters' relative cost decides, not the output type
    fade = 1.0 / c
    return agg * (wl * fade + (1 - fade))


def priming_s(strategy, uncached):
    return PRIME_US_PER_TOKEN * min(max(uncached, 0), PRIME_CAP_TOKENS) if strategy == "mtp1207" else 0.0


def modelled_time_s(strategy, uncached, workload, concurrency, out_tokens):
    return priming_s(strategy, uncached) + out_tokens / per_session_rate(strategy, workload, concurrency)


@dataclass
class Choice:
    strategy: str
    reason: str
    modelled_s: dict


def select(uncached, workload, concurrency, out_tokens, resident=STRATEGIES, override=None):
    """override: None or one of STRATEGIES. An override naming a strategy that is not resident is refused (ValueError), never silently replaced."""
    resident = tuple(resident)
    if override is not None:
        if override not in STRATEGIES: raise ValueError(f"unknown strategy {override!r}")
        if override != "native" and override not in resident: raise ValueError(f"{override} is not resident in this process (resident: {resident})")
        return Choice(override, "request override", {})
    t = {s: modelled_time_s(s, uncached, workload, concurrency, max(1, out_tokens)) for s in resident if s in STRATEGIES}
    order = [s for s in ("native", "dflash2", "mtp1207") if s in t]   # simplest first
    best = order[0]
    for s in order[1:]:
        if t[s] < t[best] * (1 - MARGIN): best = s
    return Choice(best, "modelled least time", {k: round(v, 4) for k, v in t.items()})
