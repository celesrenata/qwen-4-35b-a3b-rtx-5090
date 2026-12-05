#!/usr/bin/env python3
"""Pure-Python simulator of the speculative verification loop of the qwen4exp generate path (FEAT-004). CPU only; no engine, no I/O.
It is a MODEL of load/decode.cpp as patched by 0004 (series.spectre / series.upstream), written so the SPECTRE identities of
docs/SPECTRE_COUNTERS.md can be property-tested and so the report, draft-log, DONE-line and /metrics parsers can be fed realistic text:
  * `target` is the sequence the non-speculative greedy decode would produce (token i is the i-th generated token). A window of width T at
    position p carries T-1 drafts; the verifier yields target[p + i] for i in 0..T-1; the accepted count `a` is the longest prefix with
    draft[i] == target[p + i]; the window commits a + 1 tokens (the accepted drafts and the verifier's own token, the bonus).
    The first window is always T = 1 (decode.cpp: `produced` starts empty).
  * delivery: committed tokens are pushed one by one until --max-new tokens exist or, when `stop_eos`, the first EOS id was pushed (the EOS
    is delivered, what follows it in the same window is not). rounds, drafts offered and accepted and both histograms count the whole
    window whether or not it was delivered in full.
  * 0004's counters: a window with undelivered tokens adds them to eos_cut (the window ended on an EOS; eos_windows += 1) or to len_cut
    (the --max-new limit). A window whose last committed token is the EOS, or the max-new-th token, cuts nothing.
  * beyond the end of `target` the model continues with FILL, a neutral non-EOS token, so a schedule never runs off the sequence.
Proposals come from a schedule of (T, n_correct, from_lookup) rows, one per round after the first; when it runs out windows are T = 1.
n_correct drafts are correct, the next is wrong (a different token), and later drafts are correct again (so only the prefix rule can
reject them). Nothing here proves the engine behaves like this; it proves the counters' arithmetic is self-consistent for every case the
property tests generate, and gives the parsers text of the right shape.
"""
from __future__ import annotations
from dataclasses import dataclass, field
EOS_IDS = (248046, 248044)
FILL = 7
MAX_WIDTH = 8                    # kVerifySegMaxT: the widest verifier window
@dataclass(frozen=True)
class Window:
    T: int
    accepted: int
    lookup: bool
    drafts: tuple
    committed: tuple             # a + 1 tokens
    pushed: int                  # how many of them were delivered
    ended: str                   # "" | "eos" | "max-new": what stopped the run in this window
@dataclass
class SimResult:
    windows: list = field(default_factory=list)
    output: list = field(default_factory=list)
    max_new: int = 0
    stop_eos: bool = True
    spec_width: int = 4
    @property
    def rounds(self) -> int:
        return len(self.windows)
    @property
    def drafts_offered(self) -> int:
        return sum(w.T - 1 for w in self.windows)
    @property
    def drafts_accepted(self) -> int:
        return sum(w.accepted for w in self.windows)
    @property
    def committed(self) -> int:
        return self.rounds + self.drafts_accepted
    @property
    def delivered(self) -> int:
        return len(self.output)
    @property
    def cut(self) -> int:
        return self.committed - self.delivered
    @property
    def eos_windows(self) -> int:
        return sum(1 for w in self.windows if w.ended == "eos" and w.pushed < len(w.committed))
    @property
    def eos_cut(self) -> int:
        return sum(len(w.committed) - w.pushed for w in self.windows if w.ended == "eos")
    @property
    def len_cut(self) -> int:
        return sum(len(w.committed) - w.pushed for w in self.windows if w.ended != "eos")
    @property
    def stop_cause(self) -> str:
        return self.windows[-1].ended if self.windows else ""
    def window_hist(self) -> dict:
        return {t: sum(1 for w in self.windows if w.T == t) for t in sorted({w.T for w in self.windows})}
    def accepted_hist(self) -> dict:
        return {a: sum(1 for w in self.windows if w.accepted == a) for a in range(self.spec_width)}
    def lookup_stats(self) -> tuple:
        sel = [w for w in self.windows if w.lookup]
        return len(sel), sum(w.accepted for w in sel), sum(w.T - 1 for w in sel)
    def drafter_stats(self) -> tuple:
        sel = [w for w in self.windows if not w.lookup and w.T > 1]
        return len(sel), sum(w.accepted for w in sel), sum(w.T - 1 for w in sel)
def _tok(target, i: int) -> int:
    return target[i] if i < len(target) else FILL
def make_drafts(target, p: int, T: int, n_correct: int) -> tuple:
    """T-1 drafts for position p: the first n_correct equal the target, the next differs, the rest equal the target again."""
    out = []
    for i in range(T - 1):
        t = _tok(target, p + i)
        out.append(t if i != n_correct else (t + 1 if t + 1 not in EOS_IDS else t + 2))
    return tuple(out)
def accept_prefix(drafts, target, p: int) -> int:
    a = 0
    for i, d in enumerate(drafts):
        if d != _tok(target, p + i):
            break
        a += 1
    return a
def simulate(target, schedule=(), *, max_new: int, spec_width: int = 4, stop_eos: bool = True, eos_ids=EOS_IDS) -> SimResult:
    """Run the loop. schedule rows: (T, n_correct, from_lookup); T is clipped to spec_width (and MAX_WIDTH)."""
    if max_new < 1:
        raise ValueError("max_new must be at least 1")
    if not 1 <= spec_width <= MAX_WIDTH:
        raise ValueError(f"spec_width {spec_width} outside 1..{MAX_WIDTH}")
    res = SimResult(max_new=max_new, stop_eos=stop_eos, spec_width=spec_width)
    sched = list(schedule)
    p = 0
    while len(res.output) < max_new:
        if p == 0 or not sched:
            T, n_ok, lookup = 1, 0, False
        else:
            T, n_ok, lookup = sched.pop(0)
            T = max(1, min(int(T), spec_width, MAX_WIDTH))
        drafts = make_drafts(target, p, T, n_ok)
        a = accept_prefix(drafts, target, p)
        committed = tuple(_tok(target, p + i) for i in range(a + 1))
        pushed, ended = 0, ""
        for tok in committed:
            if len(res.output) >= max_new:
                break
            res.output.append(tok)
            pushed += 1
            if stop_eos and tok in eos_ids:
                ended = "eos"
                break
            if len(res.output) >= max_new:
                ended = "max-new"
                break
        res.windows.append(Window(T, a, bool(lookup) and T > 1, drafts, committed, pushed, ended))
        p += a + 1
        if ended == "eos":
            break
    return res
# ---------------------------------------------------------------- text the real tools print (shapes read by the parsers)
def _hist(h: dict, prefix: str = "") -> str:
    return " ".join(f"{prefix}{k}:{v}" for k, v in h.items())
def render_report(res: SimResult, *, decode_ms: float = 100.0, counters: bool = True, suffix_draft: bool = True) -> str:
    """Generate-mode stdout reduced to the lines spec_counters.parse_report reads (patch 0004's `spectre counters` line when `counters`)."""
    off, acc = res.drafts_offered, res.drafts_accepted
    rate = acc / off if off else 0.0
    lines = [f"speculation              {res.rounds} rounds of {res.spec_width}, drafts accepted {acc} of {off} ({rate:.3f}), {res.committed / res.rounds:.2f} tokens per round",
             f"window sizes             {_hist(res.window_hist(), 'T')}  (cumulative draft rule)"]
    lw, la, lo = res.lookup_stats()
    if suffix_draft:
        lines.append(f"suffix drafts            {lw} windows, drafts accepted {la} of {lo}")
    lines.append(f"accepted per round       {_hist(res.accepted_hist())}")
    if counters:
        mw, ma, mo = res.drafter_stats()
        lines.append(f"{'spectre counters':<24} non-lookup windows {mw} (T>1), drafts accepted {ma} of {mo}; lookup windows {lw}, drafts accepted {la} of {lo}; "
                     f"windows cut short by EOS {res.eos_windows} ({res.eos_cut} tokens not delivered), tokens cut by --max-new {res.len_cut}")
    lines.append("output  : " + " ".join(str(i) for i in res.output))
    lines.append(f"decode                   {res.delivered} tokens in {decode_ms} ms  ->  {res.delivered / decode_ms * 1000:.2f} tok/s")
    return "\n".join(lines) + "\n"
def render_draft_log(res: SimResult, *, window_ms=lambda T: 4.4 + 0.65 * (T - 1), pre_ms: float = 0.0, post_ms: float = 0.6) -> str:
    """The server's --draft-log: `W T accepted from_lookup pre window post`, one line per window, ahead of an `R` header line."""
    lines = ["R temp=0 S=%d" % res.spec_width]
    for w in res.windows:
        lines.append(f"W {w.T} {w.accepted} {1 if w.lookup else 0} {pre_ms:.3f} {window_ms(w.T):.3f} {post_ms:.3f}")
    return "\n".join(lines) + "\n"
def render_done(res: SimResult, *, prompt_tokens: int = 33, with_windows: bool = True) -> str:
    """One server `DONE` line (request_finish.cpp:115): DONE generated prompt prompt_ms decode_ms finish accepted offered reused hits lookups
    ram_blobs file_blobs file_mb read offloaded [windows]. `finish` is stop for an EOS end and length otherwise."""
    finish = "stop" if res.stop_cause == "eos" else "length"
    tail = f" {res.rounds}" if with_windows else ""
    return (f"DONE {res.delivered} {prompt_tokens} 10.0 50.0 {finish} {res.drafts_accepted} {res.drafts_offered} 0 0 0 0 0 0.0 {prompt_tokens} 0" + tail + "\n")
def render_metrics(results, model: str = "m") -> str:
    """The Prometheus counters the server exposes, summed over `results` (serve/prometheus.py: drafts offered and accepted, generation tokens)."""
    off = sum(r.drafts_offered for r in results)
    acc = sum(r.drafts_accepted for r in results)
    gen = sum(r.delivered for r in results)
    return (f"basalt_draft_tokens_total{{model=\"{model}\"}} {off}\nbasalt_draft_tokens_accepted_total{{model=\"{model}\"}} {acc}\n"
            f"basalt_generation_tokens_total{{model=\"{model}\"}} {gen}\n")
