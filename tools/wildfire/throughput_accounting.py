#!/usr/bin/env python3
"""The one throughput-accounting implementation of the wildfire campaign analyzers (CPU only; pure functions, reads nothing unless a CLI path is given).

WHY THIS EXISTS (the ~2x defect, found in Campaign H and earlier in Campaign G). A rate is tokens / seconds, and the two must describe the same stage of the
request. The old window rate (`agent_load.burst_metrics`, `gridlock_report.level_stats`) divided `completion_tokens` (the server's usage count: it includes the
reasoning tokens) by an interval that starts at the FIRST CONTENT EVENT. The server does not stream its reasoning as content, so those tokens are generated BEFORE
the first content event, outside the interval they were divided into. Campaign H `decode` bursts: 512 completion tokens = 256 reasoning + 256 content events; the
content events took 0.86 s (297 events/s, equal to the server's own 297.0 t/s) but 512 tokens were counted in it: 593.8 tok/s. Nothing was double counted in the
token total; the numerator spans [t_decode_start, t_end] and the denominator spans [first_stamp, t_end]. The repair is to give every numerator its own interval:
  basis `server_decode_interval`   numerator tg (the server's committed token count of the `[server] sN done` line) over [t_end - tg/rate, t_end] (clamped to
                                   t_submit): reasoning and content are both inside it. Preferred.
  basis `stream_visible`           no server line: numerator = visible tokens (completion - reasoning when the reasoning count is known; else the content events,
                                   a LOWER BOUND when events can carry several tokens), interval [first content event, t_end]. Labelled by `numerator_source`.
  basis `whole_request`            no content event: completion tokens over [t_submit, t_end].
Every figure carries its basis. Nothing here divides by a constant. Quantities kept apart per request (`account_request`):
  generated   committed token IDs (server tg when matched, else usage completion_tokens)       visible    generated - reasoning (what the client can see)
  reasoning   usage field > `reasoning_tokens` argument > exact (generated - events, only when the caller declares one token per event) > time-inferred
  delivered   tokens that reached the client as content events (= visible)                       events     len(stamps); `tokens_per_event` = delivered / events
  decode interval (server execution)  [t_end - tg/rate, t_end]       prefill interval (queue + prefill)  [t_submit, t_submit + ttft]       whole [t_submit, t_end]
Window figures (`aggregate`): tokens are clipped to the window by uniform density over the request's own numerator interval (an approximation, stated in
`attribution`), overlapping requests share one union of seconds (never a sum), and warmup / measured / drain cohorts (by submit time against explicit boundaries) are
counted separately: `cohorts`. A burst's saturation window is [max decode start, min end] over its server decode intervals (`saturation`), which is the interval in
which every session is decoding, not the interval in which every session has printed a first token.
Server-side monotonic counters: `sched_rate` reads the engine's scheduler events (patch 0015: CLOCK_MONOTONIC ns, rows per iteration). With speculation off one row is
one committed token, so rows over iteration-busy seconds is an independent server-side rate.
CLI:  throughput_accounting.py cell --requests requests.json --server-stdout server.stdout [--one-token-per-event] [--out FILE]"""
from __future__ import annotations
import argparse
import json
import pathlib
import re
import statistics
import sys

SERVER_DONE_RE = re.compile(r"^\[server\] s(\d+) done\s+pp=(\d+)/(\d+)c\s+([\d.]+)s(?:\s+([\d.]+)t/s)?\s+tg=(\d+)\s+([\d.]+)t/s"
                            r"(?:\s+acc=(\d+)%)?(?:\s+dl=([\d.]+))?\s+ttft=([\d.]+)s\s+end=(\w+)", re.M)
COLD_S = 5.0                 # unaccounted seconds of a cell's first request above which it is a cold initialization, kept out of warmed rates
RATE_TOL = 0.15              # visible event rate within this of the server rate: events are one token each and the stamp spacing is execution
OVERLAP_GATE = 0.80          # saturation window over the union of decode intervals: below it the burst did not overlap for most of its decode
BASES = ("server_decode_interval", "stream_visible", "whole_request")
# The same line read wherever `[server] sN done` begins. FLIGHTCHECK B1: Nsight's export progress text (no newline) shares the server's stdout, so a done line can begin in the middle of a
# line; the anchored reading above missed it (11 lines for 12 requests) and the one to one match then gave NO request a line. The unanchored reading finds it; tools/wildfire/log_attribution.py
# adds the process, ordinal and position identities and refuses (fail closed) a cut line, a restarted server and concatenated logs.
SERVER_DONE_RE_ANY = re.compile(SERVER_DONE_RE.pattern.removeprefix("^"))
def done_record(m: "re.Match") -> dict:
    g = m.groups()
    return {"slot": int(g[0]), "prompt": int(g[1]), "cached": int(g[2]), "prefill_s": float(g[3]), "prefill_tok_s": float(g[4]) if g[4] else None,
            "generated": int(g[5]), "decode_tok_s": float(g[6]), "acc_pct": int(g[7]) if g[7] else None, "tokens_per_window": float(g[8]) if g[8] else None,
            "ttft_s": float(g[9]), "end": g[10]}
def parse_done_lines_anchored(text: str) -> list[dict]:
    """The reading of FLIGHTCHECK and earlier: only lines that BEGIN with `[server]`. Kept for replays that must show what the old reading gave."""
    return [done_record(m) for m in SERVER_DONE_RE.finditer(text)]
def parse_done_lines(text: str) -> list[dict]:
    """The server's per-request `[server] sN done` lines, in completion order (the committed-token counter of each request), wherever a line begins (spliced output included)."""
    return [done_record(m) for m in SERVER_DONE_RE_ANY.finditer(text)]
LIVE_RE = re.compile(r"^\[server\] live \|(.*)\| total ([\d.]+)t/s", re.M)
def live_totals(text: str) -> list[dict]:
    """The server's own periodic `live | sN tg=.. R t/s | ... | total T t/s` lines: the number of sessions listed and the server's aggregate rate at that instant."""
    return [{"sessions": len(re.findall(r"\bs\d+ tg=", m[1])), "total_tok_s": float(m[2])} for m in LIVE_RE.finditer(text)]
def union(intervals) -> float:
    """Length of the union of (start, end) intervals: overlapping work is never summed as serialized time."""
    total, cur = 0.0, None
    for a, b in sorted((a, b) for a, b in intervals if b > a):
        if cur is None or a > cur[1]:
            if cur is not None:
                total += cur[1] - cur[0]
            cur = [a, b]
        else:
            cur[1] = max(cur[1], b)
    return total + (cur[1] - cur[0] if cur else 0.0)
def clip(a: float, b: float, w0: float, w1: float) -> tuple[float, float]:
    return max(a, w0), min(b, w1)
def overlap_s(iv: tuple[float, float], w0: float, w1: float) -> float:
    a, b = clip(iv[0], iv[1], w0, w1)
    return max(0.0, b - a)
def cohort_name(r: dict) -> str | None:
    """The burst cohort of a request: `pattern:level:burst`, or None for a request that belongs to no burst (warmup, drain, the sustained loop)."""
    if r.get("burst") is None or r.get("cohort") in ("warmup", "drain"):
        return None
    return f"{r.get('pattern')}:{r.get('level')}:{r['burst']}"
def match_cell(recs: list[dict], done: list[dict]) -> dict:
    """Match the completed requests of ONE cell to the cell's done lines once, one to one (FOXFIRE FLIGHTCHECK). A request is identified by its `key` (unique in the
    cell); a done line carries no request id, so equal (prompt, generated) counts are a NECESSARY condition only, and a line is never used twice.
      exact      the only request with these counts and the only line with them.
      ordered    several requests share the counts and there are as many lines: lines are taken in completion order, accepted only when the order cannot change which
                 cohort owns a line (requests of different cohorts do not overlap in time). Inside one cohort the burst's membership of the lines is exact and only
                 which of its own equal-count requests owns which of its own lines rests on completion order: counted per burst in `within_burst_ties` and reported.
                 Requests that belong to no burst (sustained loop, warmup, drain) among themselves keep the completion-order reading of the whole-cell figures.
      missing    no line with these counts.  ambiguous  the evidence cannot decide (a line count different from the request count among equal counts, a duplicate
                 request identity, a tie across overlapping cohorts, or tied lines that differ): the request gets NO line, never a neighbour's.
    Returns matches {key: done line}, status, reasons, per-cohort attribution (exact / incomplete / ambiguous / no_server_evidence), the keys of the warmup/drain
    requests, and the indices of the done lines no request took."""
    ok = [r for r in recs if r.get("ok")]
    status, reasons, matches, used, ties = {}, {}, {}, set(), {}
    def fail(r, why, st="ambiguous"):
        status[r["key"]] = st
        reasons.setdefault(r["key"], []).append(why)
    seen: dict = {}
    for r in ok:
        seen.setdefault(r["key"], []).append(r)
    groups: dict = {}
    for r in ok:
        if len(seen[r["key"]]) > 1:
            fail(r, f"duplicate request identity {r['key']!r}: {len(seen[r['key']])} records")
        else:
            groups.setdefault((r.get("prompt_tokens"), r.get("completion_tokens")), []).append(r)
    lines: dict = {}
    for i, d in enumerate(done):
        lines.setdefault((d["prompt"], d["generated"]), []).append(i)
    for gk, rs in groups.items():
        rs = sorted(rs, key=lambda r: (r["t_end"], r["key"]))
        ix = lines.get(gk, [])
        if not ix:
            for r in rs:
                fail(r, f"no done line with prompt={gk[0]} generated={gk[1]}", "missing")
        elif len(ix) != len(rs):
            word = "duplicate done line(s)" if len(ix) > len(rs) else "missing done line(s)"
            for r in rs:
                fail(r, f"{len(rs)} request(s) and {len(ix)} done line(s) with prompt={gk[0]} generated={gk[1]}: {word}, the attribution is ambiguous")
        elif len(rs) == 1:
            matches[rs[0]["key"]], status[rs[0]["key"]] = done[ix[0]], "exact"
            used.add(ix[0])
        else:
            bad = []
            for a in range(len(rs)):
                for b in range(a + 1, len(rs)):
                    ca, cb = cohort_name(rs[a]), cohort_name(rs[b])
                    if ca != cb and not (rs[a]["t_end"] < rs[b]["t_submit"] or rs[b]["t_end"] < rs[a]["t_submit"]):
                        bad.append(f"tie across overlapping cohorts {ca} / {cb}: the order of the lines does not tell which request owns which")
            if bad:
                for r in rs:
                    for why in sorted(set(bad)):
                        fail(r, why)
            else:
                for r, i in zip(rs, ix):
                    matches[r["key"]], status[r["key"]] = done[i], "ordered"
                    used.add(i)
                for c in {cohort_name(r) for r in rs} - {None}:
                    ties[c] = ties.get(c, 0) + sum(1 for r in rs if cohort_name(r) == c)
    for r in ok:
        status.setdefault(r["key"], "ambiguous")
    cohorts: dict = {}
    for r in ok:
        c = cohort_name(r)
        if c is not None:
            cohorts.setdefault(c, []).append(r["key"])
    out_c, cohort_matches = {}, {}
    index_of = {id(d): i for i, d in enumerate(done)}
    for c, keys in cohorts.items():
        st = [status[k] for k in keys]
        why = sorted({x for k in keys for x in reasons.get(k, [])})
        if any(x == "ambiguous" for x in st):
            att = "ambiguous"
        elif all(x == "missing" for x in st) and not done:
            att = "no_server_evidence"
            why = ["no done line in the cell"]
        elif any(x == "missing" for x in st):
            att = "incomplete"
        else:
            att = "exact"
            if any(x == "ordered" for x in st):
                idx = sorted(index_of[id(matches[k])] for k in keys)
                if idx != list(range(idx[0], idx[0] + len(idx))):
                    att, why = "ambiguous", ["the burst's tied lines do not form one contiguous block of the done list"]
        out_c[c] = {"attribution": att, "reasons": why, "requests": len(keys), "matched": sum(1 for k in keys if k in matches and att != "ambiguous"), "keys": keys,
                    "within_burst_ties": ties.get(c, 0)}
        cohort_matches[c] = {k: matches[k] for k in keys if k in matches} if att in ("exact", "incomplete") else {}
    if any(v["attribution"] == "ambiguous" for v in out_c.values()):
        for c, v in out_c.items():
            if v["attribution"] == "ambiguous":
                for k in v["keys"]:
                    matches.pop(k, None)
                    status[k] = "ambiguous"
    return {"matches": matches, "status": status, "reasons": reasons, "cohorts": out_c, "cohort_matches": cohort_matches,
            "warmup_drain": [r["key"] for r in ok if cohort_name(r) is None], "unmatched_done": [i for i in range(len(done)) if i not in used],
            "attribution": "ambiguous" if any(v["attribution"] == "ambiguous" for v in out_c.values()) or any(x == "ambiguous" for x in status.values()) else "ok"}
def match_done(recs: list[dict], done: list[dict]) -> dict:
    """{record key: done line} of the whole cell, from `match_cell` (one to one, fail closed on ambiguity: such a request has no line)."""
    return match_cell(recs, done)["matches"]
def account_request(rec: dict, done: dict | None = None, *, reasoning_tokens: int | None = None, one_token_per_event: bool = False,
                    assume_streamed: bool = False) -> dict:
    """All numerators and intervals of one completed request. `rec`: t_submit, t_end, stamps, completion_tokens, prompt_tokens (one clock). `done`: its matched
    server line. `reasoning_tokens`: the usage count when the server reports one. `one_token_per_event`: the caller knows speculation is off (each content event is
    one token), which makes generated - events the exact reasoning count. `assume_streamed`: legacy sustained-load callers that have neither: every completion
    token is taken as streamed (flagged: it is wrong for a reasoning model)."""
    st = rec.get("stamps") or []
    ct = rec.get("completion_tokens") or 0
    t0, t1 = rec["t_submit"], rec["t_end"]
    flags: list[str] = []
    acc: dict = {"key": rec.get("key"), "t_submit": t0, "t_end": t1, "stream_events": len(st), "first_stamp": st[0] if st else None, "flags": flags, "_stamps": st,
                 "prompt_tokens": rec.get("prompt_tokens"), "finish_reason": rec.get("finish_reason")}
    generated, gsrc = (done["generated"], "server_done_line") if done else (ct, "usage_completion_tokens")
    acc.update(generated_tokens=generated, generated_source=gsrc, completed=1)
    if done and done["generated"] != ct:
        flags.append("server_usage_disagree")
    reasoning, rsrc = None, "unknown"
    if reasoning_tokens is not None:
        reasoning, rsrc = reasoning_tokens, "usage_field"
    elif one_token_per_event and st:
        reasoning, rsrc = max(0, generated - len(st)), "generated_minus_events_exact"
    elif done and st:
        gap = st[0] - t0 - done["ttft_s"]
        reasoning, rsrc = max(0, min(generated, round(gap * done["decode_tok_s"]))), "first_event_gap_times_server_rate_inferred"
    elif assume_streamed:
        reasoning, rsrc = 0, "assumed_zero_legacy"
        flags.append("reasoning_assumed_zero")
    acc.update(reasoning_tokens=reasoning, reasoning_source=rsrc)
    if reasoning is not None:
        visible, vsrc = max(0, generated - reasoning), "generated_minus_reasoning"
    else:
        visible, vsrc = len(st), "events_lower_bound"
        flags.append("visible_is_event_count_lower_bound")
    acc.update(visible_tokens=visible, visible_source=vsrc, delivered_tokens=visible, tokens_per_event=(visible / len(st)) if st else None)
    # intervals
    acc["whole_interval"] = (t0, t1)
    if done:
        dur = generated / done["decode_tok_s"] if done["decode_tok_s"] > 0 else 0.0
        acc["decode_interval"] = (max(t0, t1 - dur), t1)
        acc["prefill_interval"] = (t0, t0 + done["ttft_s"])
        acc["prefill_tokens"] = max(0, (rec.get("prompt_tokens") or done["prompt"]) - done["cached"])
        acc["server_decode_tok_s"], acc["server_ttft_s"], acc["server_prefill_s"], acc["end_reason"] = done["decode_tok_s"], done["ttft_s"], done["prefill_s"], done["end"]
        acc["unaccounted_s"] = (t1 - t0) - done["ttft_s"] - dur
        acc.update(basis="server_decode_interval", numerator=generated, numerator_source="server_done_line", interval=acc["decode_interval"], density="uniform")
    elif st:
        acc["decode_interval"] = (st[0], t1)
        acc.update(basis="stream_visible", numerator=visible, numerator_source=vsrc, interval=(st[0], t1), density="event_share")
        if reasoning:
            flags.append("reasoning_before_first_event_not_in_interval")
    else:
        acc["decode_interval"] = (t0, t1)
        acc.update(basis="whole_request", numerator=generated, numerator_source=gsrc, interval=(t0, t1), density="uniform")
    if done and st and len(st) > 1:
        gaps = st[-1] - st[0]
        if gaps > 0 and (len(st) - 1) / gaps > done["decode_tok_s"] * (1 + RATE_TOL) and len(st) > 2:
            flags.append("delivery_not_execution")
    return acc
def tokens_in_window(acc: dict, w0: float, w1: float) -> float:
    """Tokens of the request's numerator that fall inside [w0, w1): uniform density over its own interval (server basis, whole request) or the share of its content
    events inside the window (stream basis, where the numerator is the visible tokens)."""
    if acc["basis"] == "stream_visible":
        st = acc.get("_stamps") or []
        return acc["numerator"] * sum(1 for t in st if w0 <= t < w1) / len(st) if st else 0.0
    a, b = acc["interval"]
    return acc["numerator"] * overlap_s((a, b), w0, w1) / (b - a) if b > a else 0.0
def prefill_tokens_in_window(acc: dict, w0: float, w1: float) -> float:
    if "prefill_interval" not in acc:
        return 0.0
    a, b = acc["prefill_interval"]
    return acc["prefill_tokens"] * overlap_s((a, b), w0, w1) / (b - a) if b > a else 0.0
def account_cell(recs: list[dict], server_text: str | None = None, *, one_token_per_event: bool = False, assume_streamed: bool = False,
                 reasoning: dict | None = None) -> list[dict]:
    """account_request for every ok request of a cell; the done lines are matched by prompt and generated counts (never shifted). `reasoning`: {key: usage count}."""
    done = parse_done_lines(server_text) if server_text else []
    m = match_done(recs, done)
    out = []
    for r in recs:
        if not r.get("ok") or r.get("completion_tokens") is None:
            continue
        a = account_request(r, m.get(r["key"]), reasoning_tokens=(reasoning or {}).get(r["key"]), one_token_per_event=one_token_per_event, assume_streamed=assume_streamed)
        for k in ("level", "burst", "agent", "item", "pattern"):
            if k in r:
                a[k] = r[k]
        if server_text is not None and done and r["key"] not in m:
            a["flags"].append("server_line_unmatched")
        out.append(a)
    first = min(out, key=lambda x: x["t_submit"]) if out else None
    for a in out:
        if a is first and a.get("unaccounted_s") is not None and a["unaccounted_s"] > COLD_S:
            a["flags"].append("cold_init")
    return out
def cohort_of(acc: dict, w0: float, w1: float) -> str:
    """warmup: submitted before w0; measured: submitted in [w0, w1); drain: submitted at or after w1 (explicit boundaries)."""
    t = acc["t_submit"]
    return "warmup" if t < w0 else ("measured" if t < w1 else "drain")
def aggregate(accs: list[dict], w0: float, w1: float) -> dict:
    """Window figures over [w0, w1). `decode_active_s` is the union of the requests' own numerator intervals clipped to the window (overlap is never summed).
    Rates: committed tokens in window per decode-active second, and per window second. Cohorts and every numerator are reported beside the rate."""
    span = w1 - w0
    sel = [a for a in accs if a["completed"] and overlap_s(a["whole_interval"], w0, w1) > 0]
    tok = sum(tokens_in_window(a, w0, w1) for a in sel)
    active = union(clip(*a["interval"], w0, w1) for a in sel)
    inflight = union(clip(*a["whole_interval"], w0, w1) for a in sel)
    inp = sum(prefill_tokens_in_window(a, w0, w1) for a in sel)
    pre_active = union(clip(*a["prefill_interval"], w0, w1) for a in sel if "prefill_interval" in a)
    cohorts: dict = {"warmup": 0, "measured": 0, "drain": 0}
    for a in sel:
        cohorts[cohort_of(a, w0, w1)] += 1
    basis = {b: sum(1 for a in sel if a["basis"] == b) for b in BASES}
    return {"window": [w0, w1], "window_s": span, "requests_overlapping": len(sel), "cohorts": cohorts, "basis_counts": basis,
            "committed_tokens_in_window": tok, "decode_active_s": active, "tok_per_decode_active_s": tok / active if active > 0 else None,
            "tok_per_window_s": tok / span if span > 0 else None, "in_flight_s": inflight, "no_request_in_flight_s": span - inflight,
            "input_tokens_in_window": inp, "prefill_active_s": pre_active, "input_tok_per_window_s": inp / span if span > 0 else None,
            "numerators_whole_requests": {"generated": sum(a["generated_tokens"] for a in sel), "visible": sum(a["visible_tokens"] for a in sel),
                                          "reasoning": sum(a["reasoning_tokens"] or 0 for a in sel), "reasoning_known": sum(1 for a in sel if a["reasoning_tokens"] is not None),
                                          "delivered": sum(a["delivered_tokens"] for a in sel), "stream_events": sum(a["stream_events"] for a in sel),
                                          "completions": len(sel)},
            "attribution": "uniform density over each request's own numerator interval (server basis) or content-event share (stream basis); an approximation inside a request"}
def saturation(accs: list[dict]) -> tuple[float, float] | None:
    """[max decode start, min end] over the burst's decode intervals: every session is decoding and none has finished. None when the burst never overlapped."""
    if not accs:
        return None
    a, b = max(x["decode_interval"][0] for x in accs), min(x["t_end"] for x in accs)
    return (a, b) if b > a else None
def burst_account(accs: list[dict], level: int | None = None) -> dict:
    """One burst: the saturation window, the committed tokens inside it, the aggregate rate and `overlap` = saturation window / union of the decode intervals
    (gate OVERLAP_GATE). A burst below the gate did not decode simultaneously for most of its
    decode time, whatever its nominal session count."""
    w = saturation(accs)
    uni = union(a["decode_interval"] for a in accs)
    rec = {"level": level, "requests": len(accs), "bases": sorted({a["basis"] for a in accs}), "decode_union_s": uni, "saturation_window": list(w) if w else None,
           "saturation_window_s": None, "tokens_in_saturation_window": None, "aggregate_tok_s": None, "overlap": None, "overlap_ok": False,
           "server_decode_tok_s_per_request": [a["server_decode_tok_s"] for a in accs if "server_decode_tok_s" in a]}
    if w:
        tok = sum(tokens_in_window(a, w[0], w[1]) for a in accs)
        rec.update(saturation_window_s=w[1] - w[0], tokens_in_saturation_window=tok, aggregate_tok_s=tok / (w[1] - w[0]),
                   overlap=(w[1] - w[0]) / uni if uni > 0 else None)
        rec["overlap_ok"] = rec["overlap"] is not None and rec["overlap"] >= OVERLAP_GATE
    return rec
def sched_rate(records: list[dict], *, spec_off: bool) -> dict:
    """Server-side rate from the scheduler events (CLOCK_MONOTONIC ns): per `active_count`, iterations, committed rows, busy seconds (union of the iteration
    intervals) and rows per busy second. Committed tokens equal rows only with speculation off (`spec_off=True`, else the token figure is null). Prefill iterations
    (prefill_tokens > 0) are listed apart and are not part of the decode rate."""
    its: dict[int, list[dict]] = {}
    for r in records:
        if r.get("ev") == "iter" and "t_ns" in r and "packed_rows" in r:
            its.setdefault(r["iter"], []).append(r)
    by: dict[int, dict] = {}
    prefill_n = 0
    for it, ws in sorted(its.items()):
        if any(w.get("prefill_tokens", 0) > 0 for w in ws):
            prefill_n += 1
            continue
        k = ws[0]["active_count"]
        e = by.setdefault(k, {"iterations": 0, "rows": 0, "iv": []})
        e["iterations"] += 1
        e["rows"] += sum(w["packed_rows"] for w in ws)
        e["iv"].append((min(w["t_ns"] for w in ws) / 1e9, max(w["t_end_ns"] for w in ws) / 1e9))
    out = {}
    for k, e in sorted(by.items()):
        busy = union(e["iv"])
        out[str(k)] = {"iterations": e["iterations"], "rows": e["rows"], "busy_s": busy, "committed_tokens": e["rows"] if spec_off else None,
                       "committed_tok_per_busy_s": e["rows"] / busy if spec_off and busy > 0 else None, "rows_per_iteration": e["rows"] / e["iterations"]}
    return {"spec_off": spec_off, "by_active_count": out, "prefill_iterations_excluded": prefill_n, "clock": "CLOCK_MONOTONIC"}
def account_bench_request(rec: dict) -> dict:
    """One single-session `bench.json` request (spec_bench_client): no per-event timestamps survive, so the committed-token rate is the server's (`done` line, the
    figure the campaign tables quote) and the client's `decode_tok_s` (usage tokens over the content-event span, reasoning included) is reported beside it, uncorrected."""
    done = rec.get("done") if rec.get("done_matched") else None
    out = {"id": rec.get("id"), "generated_tokens": done["generated"] if done else rec.get("completion_tokens"), "generated_source": "server_done_line" if done else "usage_completion_tokens",
           "content_events": rec.get("content_events"), "server_decode_tok_s": done["decode_tok_s"] if done else None, "server_ttft_s": done["ttft_s"] if done else None,
           "server_prefill_tok_s": done.get("prefill_tok_s") if done else None, "client_decode_tok_s_uncorrected": rec.get("decode_tok_s"), "end": done["finish"] if done and "finish" in done else rec.get("finish_reason")}
    out["client_over_server"] = out["client_decode_tok_s_uncorrected"] / out["server_decode_tok_s"] if out["server_decode_tok_s"] and out["client_decode_tok_s_uncorrected"] else None
    out["tokens_without_content_event_lower_bound"] = (out["generated_tokens"] or 0) - (out["content_events"] or 0)
    return out
def median(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None
def cell_report(recs: list[dict], server_text: str | None, *, one_token_per_event: bool = False, reasoning: dict | None = None) -> dict:
    """Per-burst and per-(pattern, level) canonical figures of an agent_load burst cell (requests grouped by pattern, level, burst)."""
    accs = account_cell(recs, server_text, one_token_per_event=one_token_per_event, reasoning=reasoning)
    groups: dict = {}
    for a in accs:
        groups.setdefault((a.get("pattern"), a.get("level"), a.get("burst", 0)), []).append(a)
    bursts = [dict(burst_account(g, k[1]), pattern=k[0], burst=k[2]) for k, g in sorted(groups.items(), key=lambda kv: (str(kv[0][0]), kv[0][1] or 0, kv[0][2]))]
    cell = match_cell(recs, parse_done_lines(server_text) if server_text else [])
    for b in bursts:
        c = cell["cohorts"].get(f"{b['pattern']}:{b['level']}:{b['burst']}", {"attribution": "no_server_evidence", "reasons": []})
        b["attribution"], b["attribution_reasons"] = c["attribution"], c["reasons"]
        if c["attribution"] in ("ambiguous", "incomplete"):      # fail closed: a rate that rests on a guessed or absent line is not published
            b.update(aggregate_tok_s=None, tokens_in_saturation_window=None, overlap=None, overlap_ok=False, server_decode_tok_s_per_request=[])
    levels = {}
    for (pat, lv) in sorted({(b["pattern"], b["level"]) for b in bursts}, key=lambda x: (str(x[0]), x[1] or 0)):
        bs = [b for b in bursts if b["pattern"] == pat and b["level"] == lv]
        good = [b for b in bs if b["overlap_ok"]]
        levels[f"{pat}:{lv}"] = {"bursts": len(bs), "valid_bursts": len(good), "aggregate_tok_s_median": median(b["aggregate_tok_s"] for b in good),
                                 "aggregate_tok_s_all_median": median(b["aggregate_tok_s"] for b in bs),
                                 "per_request_server_tok_s_median": median(x for b in good for x in b["server_decode_tok_s_per_request"]),
                                 "min_overlap": min((b["overlap"] for b in bs if b["overlap"] is not None), default=None)}
    flags = sorted({f for a in accs for f in a["flags"]})
    return {"requests": len(recs), "accounted": len(accs), "flags": flags, "bursts": bursts, "levels": levels}
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("cell")
    c.add_argument("--requests", required=True)
    c.add_argument("--server-stdout")
    c.add_argument("--one-token-per-event", action="store_true")
    c.add_argument("--out")
    a = ap.parse_args(argv)
    try:
        recs = json.loads(pathlib.Path(a.requests).read_text())
        text = pathlib.Path(a.server_stdout).read_text() if a.server_stdout else None
    except (OSError, ValueError) as e:
        print(f"throughput_accounting: {e}", file=sys.stderr)
        return 2
    doc = cell_report(recs, text, one_token_per_event=a.one_token_per_event)
    s = json.dumps(doc, indent=1, sort_keys=True, default=list) + "\n"
    if a.out:
        pathlib.Path(a.out).write_text(s)
    else:
        print(s, end="")
    return 0
if __name__ == "__main__":
    sys.exit(main())
