#!/usr/bin/env python3
"""FIREBREAK sustained six-agent continuous-batching workload (CPU side client; the server is the system under test).
The Q v2 six-session correctness run had 185 of 190 verify windows at width 1: it proved isolation, not concurrent speculative throughput. This workload keeps
`--agents` (6) clients busy at once, each looping over its own seeded sequence of requests with a seeded think time (0.2 to 1.0 s) between a reply and the next
request, against one server started with `--max-running` at least the agent count, so requests overlap for the whole measured window.
Requests: the graded task set of task_eval.py at 8K context (structured, tool_call, coding, retrieval at 8K; the 32K retrievals are left out) and the two
novel_code-8K workloads of gen_spec_workloads.py (ungraded, they supply decode-heavy load). Phases (seconds, defaults 30 / 240 / 30): warmup (agents run, nothing counted),
measure (counted), drain (no new requests; in-flight ones finish). A request counts when it was submitted inside the measure window; its tokens are attributed to
the window in proportion to the share of its content events that fell inside it (a speculative round delivers several tokens in one event).
  agent_load.py --base-url URL --out DIR [--agents 6] [--seed N] [--warmup 30 --measure 240 --drain 30] [--draft-log FILE] [--speculative]
                [--workloads DIR] [-- SERVER_COMMAND]
Report (report.json): per-agent tok/s, aggregate tok/s, Jain fairness of the per-agent tok/s, TTFT P50/P95/P99, request latency P95/P99, inter-token gap P95/P99,
validated tasks (the task_eval checkers; novel_code is ungraded and never counts) per GPU-hour from the harness wall time, and with --draft-log the fraction of
verify windows wider than 1. On a speculative arm a fraction below 25 % marks the cell `not_speculative_concurrency`: it measured batching, not concurrent speculation.
GRIDLOCK additions (FOXFIRE; the F-06 sustained loop and compute_metrics are unchanged, so cell C repeats F-06 exactly):
  --burst decode|conc|arrival --levels 1,2,4,6 [--repeats N]   one server, a sequence of synchronized bursts: at each level L, L clients submit at one barrier.
      decode   short prompts (DECODE_PROMPTS, under 100 tokens) with long outputs: every prompt is prefilled within the first rounds, then the window from the LAST first
               token to the FIRST completion has all L sequences decoding and no prefill. This is the nearest valid equivalent of decode-only saturation: the server has
               no decode-only switch, and a request's prefill cannot be separated from its admission.
      conc     (Campaign H) the decode prompts with sequence i always sending prompt i and the same 512-token budget at every level and repeat: the matched per-sequence workload of the 1/2/4/6 concurrency transition.
      arrival  the F-06 request mix (graded tasks and novel_code-8K) arriving together: batched prefill competing with decode.
  separated_metrics() (report.json `separated`, also for the sustained run when the server stdout is present) keeps apart: output tokens per wall second, per
  decode-active second (union of [first token, end] intervals, never their sum), input tokens per second, combined, the per-request server decode rate of the
  `[server] sN done ... tg=N R t/s` line (the primary rate: client event spacing reads about 2x high), queueing (server ttft minus server prefill time),
  completion time, per-agent throughput, time with no request in flight, and drafting time from the draft log. GPU prefill/decode/idle time is not observable
  from the client: it is null, with its source (gridlock_trace.py on the nsys export).
Exit 0 when the run completed and every agent finished at least one measured request, 1 otherwise, 2 on bad usage."""
from __future__ import annotations
import argparse
import json
import pathlib
import re
import sys
import threading
import time
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_spec_workloads as gw  # noqa: E402
import spec_bench_client as sbc  # noqa: E402
import task_eval as te  # noqa: E402
import throughput_accounting as ta  # noqa: E402
ROOT = HERE.parents[1]
WORKLOADS = ROOT / "results" / "wildfire" / "firebreak" / "workloads"
NOVEL_ITEMS = ("novel_code-8K-0", "novel_code-8K-1")
SPECULATIVE_WIDTH_MIN = 0.25
THINK_S = (0.2, 1.0)
def graded_ids() -> list[str]:
    return [t["id"] for t in te.all_tasks() if not (t["kind"] == "retrieval" and t["approx_prompt_tokens"] > 8192)]
def agent_schedule(seed: int, agent: int, n: int = 400) -> list[dict]:
    """The agent's request sequence: a pure function of (seed, agent). 70 % graded tasks, 30 % novel code; think time uniform in THINK_S."""
    r = gw.Rng(seed * 1000003 + agent * 7919 + 11)
    tasks = graded_ids()
    out = []
    for _ in range(n):
        pick = r.next() % 10
        item = tasks[r.next() % len(tasks)] if pick < 7 else NOVEL_ITEMS[r.next() % len(NOVEL_ITEMS)]
        out.append({"item": item, "think_s": round(THINK_S[0] + (r.next() % 1000) / 1000.0 * (THINK_S[1] - THINK_S[0]), 3)})
    return out
def request_for(item: str, workloads: pathlib.Path = WORKLOADS) -> tuple[list[dict], int]:
    if item in NOVEL_ITEMS:
        e = json.loads((workloads / "workloads.json").read_text())["items"][item]
        return gw.messages_for(e["recipe"]), e["max_new"]
    t = next(t for t in te.all_tasks() if t["id"] == item)
    return te.messages(t), te.MAX_NEW[t["kind"]]
# ---------------------------------------------------------------- metrics (pure)
def jain(xs: list[float]) -> float | None:
    """Jain's fairness index (sum x)^2 / (n sum x^2): 1.0 for equal shares, 1/n when one agent takes everything; None for no throughput at all."""
    s2 = sum(x * x for x in xs)
    return (sum(xs) ** 2) / (len(xs) * s2) if xs and s2 > 0 else None
def tokens_in_window(rec: dict, w0: float, w1: float) -> float:
    """Legacy event-share attribution (throughput_accounting basis `stream_visible` with every completion token taken as streamed). Valid for sustained-load windows
    much longer than a request; NOT for a short saturation window of a reasoning model (use throughput_accounting.tokens_in_window on a server-basis account)."""
    st = rec["stamps"]
    if not st or not rec.get("completion_tokens"):
        return 0.0
    return ta.tokens_in_window(ta.account_request(rec, None, assume_streamed=True), w0, w1)
def pct(values, q):
    return te.percentile(values, q)
def compute_metrics(recs: list[dict], agents: int, w0: float, w1: float, wall_s: float, graded_pass: dict | None = None) -> dict:
    """recs: one per request with t_submit, t_end, stamps (all in the same clock as w0, w1), completion_tokens, agent, ok. Counted: submitted in [w0, w1)."""
    counted = [r for r in recs if w0 <= r["t_submit"] < w1 and r.get("ok")]
    span = w1 - w0
    per_agent = {a: sum(tokens_in_window(r, w0, w1) for r in recs if r["agent"] == a and r.get("ok")) / span for a in range(agents)}
    ttft = [(r["stamps"][0] - r["t_submit"]) * 1000 for r in counted if r["stamps"]]
    lat = [(r["t_end"] - r["t_submit"]) * 1000 for r in counted]
    gaps = [(b - a) * 1000 for r in counted for a, b in zip(r["stamps"], r["stamps"][1:])]
    validated = sum(1 for r in counted if graded_pass and graded_pass.get(r["key"]))
    graded = sum(1 for r in counted if graded_pass is not None and r["key"] in graded_pass)
    return {"window_s": span, "per_agent_tok_s": {str(a): v for a, v in per_agent.items()}, "aggregate_tok_s": sum(per_agent.values()),
            "jain_fairness": jain(list(per_agent.values())), "min_agent_over_mean": (min(per_agent.values()) / (sum(per_agent.values()) / agents)) if sum(per_agent.values()) > 0 else None,
            "ttft_ms": {"p50": pct(ttft, 50), "p95": pct(ttft, 95), "p99": pct(ttft, 99), "n": len(ttft)},
            "latency_ms": {"p50": pct(lat, 50), "p95": pct(lat, 95), "p99": pct(lat, 99), "n": len(lat)},
            "inter_token_ms": {"p50": pct(gaps, 50), "p95": pct(gaps, 95), "p99": pct(gaps, 99), "n": len(gaps)},
            "requests_counted": len(counted), "requests_per_agent": {str(a): sum(1 for r in counted if r["agent"] == a) for a in range(agents)},
            "graded_requests": graded, "validated_tasks": validated, "wall_s": wall_s,
            "validated_tasks_per_gpu_hour": validated * 3600.0 / wall_s if wall_s > 0 else None,
            "validated_tasks_per_gpu_hour_basis": "harness wall time (warmup + measure + drain), not the measure window alone"}
# ---------------------------------------------------------------- GRIDLOCK: separated metrics (pure)
SERVER_DONE_RE = ta.SERVER_DONE_RE
DECODE_PROMPTS = [f"Write a long, detailed story about the lighthouse keeper of harbour {i}, in at least 900 words, without headings." for i in range(8)]
DECODE_MAX_NEW = 512
def server_done(text: str) -> list[dict]:
    """The server's per-request `[server] sN done` lines, in completion order (parsed by throughput_accounting)."""
    return ta.parse_done_lines(text)
def union_s(intervals) -> float:
    """Length of the union of (start, end) intervals: overlapping work is never summed as serialized time."""
    return ta.union(intervals)
def match_done(recs: list[dict], done: list[dict]) -> dict:
    """{record key: done line}: requests in completion order matched to done lines with equal prompt and generated counts (usage), each line used once."""
    return ta.match_done(recs, done)
def done_gate(recs: list[dict], done: list[dict], server_expected: bool, stdout_present: bool, stdout_text: str | None = None) -> dict:
    """The server-done-line gate: pass / fail / inconclusive / not_applicable (no server was started by this run). Server token accounting is the contract: every
    request the client counted must have its own `[server] sN done` line with the same prompt and generated token counts (match_done). A client-side success,
    an exit code or a populated report is not evidence that the server delivered the tokens."""
    if not server_expected:
        return {"gate": "server-done-line", "result": "not_applicable", "reasons": ["no server command: the done lines are not this run's evidence"]}
    ok = [r for r in recs if r.get("ok")]
    if not stdout_present:
        return {"gate": "server-done-line", "result": "inconclusive", "reasons": ["the server stdout was not collected: absent evidence, not a negative"], "requests": len(ok), "done_lines": 0}
    if stdout_text is not None and "[server]" not in stdout_text:
        return {"gate": "server-done-line", "result": "inconclusive", "reasons": ["the stdout carries no `[server]` line: it is not a basalt server's output (a stand-in server has no done lines)"], "requests": len(ok), "done_lines": 0}
    if not ok:
        return {"gate": "server-done-line", "result": "inconclusive", "reasons": ["no request completed: nothing to account"], "requests": 0, "done_lines": len(done)}
    m = match_done(recs, done)
    missing = [r["key"] for r in ok if r["key"] not in m]
    why = []
    if stdout_text is not None:
        import log_attribution as la                       # process identity and cut lines (ASCENSION E3): a restarted server, concatenated logs or a cut done line fail closed
        why += la.log_findings(stdout_text)
    if not done:
        why.append("the server printed no `[server] sN done` line for any request")
    elif missing:
        why.append(f"{len(missing)} of {len(ok)} requests have no done line with equal prompt and generated token counts (missing line or server/client token accounting disagree): {missing[:6]}")
    return {"gate": "server-done-line", "result": "pass" if not why else "fail", "reasons": why, "requests": len(ok), "done_lines": len(done), "matched": len(m), "unmatched_keys": missing}
def _accounts(recs: list[dict], done: list[dict], matched: dict | None = None) -> list[dict]:
    """throughput_accounting accounts of the ok requests, each with its matched server done line (server basis) or, unmatched, the stream basis.
    `matched` is the cell's one-to-one match (ta.match_cell); without it the match is made over `done` as the whole cell."""
    m = ta.match_done(recs, done) if matched is None else matched
    out = []
    for r in recs:
        if r.get("ok") and r.get("completion_tokens") is not None:
            a = ta.account_request(r, m.get(r["key"]))
            a["agent"] = r.get("agent")
            if r["key"] not in m and done:
                a["flags"].append("server_line_unmatched")
            out.append(a)
    return out
def separated_metrics(recs: list[dict], done: list[dict], w0: float, w1: float, agents: int, draft: dict | None = None) -> dict:
    """The GRIDLOCK metric set over the window [w0, w1) (definitions in the module docstring), every numerator on its own interval (throughput_accounting).
    recs carry t_submit, t_end, stamps, prompt_tokens, completion_tokens. `output_tokens` are committed tokens inside the window; `decode_active_s` is the union of
    the requests' decode execution intervals (server basis; stream basis when a request has no done line); `accounting` holds every numerator and the cohorts."""
    span = w1 - w0
    counted = [r for r in recs if w0 <= r["t_submit"] < w1 and r.get("ok")]
    m = ta.match_done(recs, done)
    accs = _accounts(recs, done)
    agg = ta.aggregate(accs, w0, w1)
    out_tok, decode_active = agg["committed_tokens_in_window"], agg["decode_active_s"]
    inflight = union_s([ta.clip(r["t_submit"], r["t_end"], w0, w1) for r in recs])
    inp = sum((r.get("prompt_tokens") or 0) - (m[r["key"]]["cached"] if r["key"] in m else 0) for r in counted)
    rates = [m[r["key"]]["decode_tok_s"] for r in counted if r["key"] in m]
    queue = [max(0.0, m[r["key"]]["ttft_s"] - m[r["key"]]["prefill_s"]) for r in counted if r["key"] in m]
    comp = [r["t_end"] - r["t_submit"] for r in counted]
    per_agent = {str(a): sum(ta.tokens_in_window(x, w0, w1) for x in accs if x["agent"] == a) / span for a in range(agents)}
    return {"window_s": span, "output_tokens": out_tok, "output_tok_per_wall_s": out_tok / span if span > 0 else None,
            "decode_active_s": decode_active, "output_tok_per_decode_active_s": out_tok / decode_active if decode_active > 0 else None,
            "input_tokens": inp, "input_tok_s": inp / span if span > 0 else None, "combined_tok_s": (inp + out_tok) / span if span > 0 else None,
            "accounting": {k: agg[k] for k in ("cohorts", "basis_counts", "numerators_whole_requests", "attribution")},
            "server_decode_tok_s": {"p50": pct(rates, 50), "p5": pct(rates, 5), "p95": pct(rates, 95), "n": len(rates),
                                    "source": "[server] sN done tg=N R t/s (per request; never summed across overlapping requests)"},
            "queueing_s": {"p50": pct(queue, 50), "p95": pct(queue, 95), "n": len(queue), "definition": "server ttft minus server prefill seconds of the done line"},
            "completion_s": {"p50": pct(comp, 50), "p95": pct(comp, 95), "n": len(comp)},
            "per_agent_tok_s": per_agent, "no_request_in_flight_s": span - inflight,
            "done_matched": len([r for r in counted if r["key"] in m]), "done_unmatched": len([r for r in counted if r["key"] not in m]),
            "drafting_s": (draft["mean_ms"]["pre_ms"] * draft["windows"] / 1000.0) if draft and draft.get("windows") else None,
            "drafting_basis": "draft log pre_ms summed over every window of the server run (the log has no timestamps: not clipped to the window)",
            "prefill_gpu_s": None, "decode_gpu_s": None, "scheduler_idle_gpu_s": None,
            "gpu_time_source": "tools/wildfire/gridlock_trace.py on the nsys sqlite export of a trace cell"}
def saturation_window(burst: list[dict], done: list[dict] | None = None) -> tuple[float, float] | None:
    """[max decode start, first completion] of one burst over the decode execution intervals (server basis; first content event when no done line): every sequence is
    decoding and none has finished. None when a request failed or the burst never overlapped."""
    ok = [r for r in burst if r.get("ok") and r["stamps"]]
    if len(ok) != len(burst) or not ok:
        return None
    return ta.saturation(_accounts(burst, done or []))
def burst_metrics(burst: list[dict], done: list[dict], level: int, matched: dict | None = None, attribution: dict | None = None) -> dict:
    """Decode-saturation figures of one burst (throughput_accounting.burst_account): committed tokens inside the saturation window, its length, the per-request
    server decode rates, and overlap = saturation window over the union of the decode intervals. `accounting_version` 3: the burst reads only the done lines of its own
    requests. The caller matches the whole cell ONCE (`ta.match_cell`) and passes this burst's lines as `matched` and its cohort verdict as `attribution`
    (cell["cohort_matches"][name], cell["cohorts"][name]). Without them `done` must be exactly this burst's lines (one per request): a longer list is the whole cell's,
    and a burst cannot pick its lines out of it. An ambiguous or incomplete attribution gives null rates and the reasons (version 2 matched every burst against the
    whole cell's list: equal-length bursts read the first burst's lines). `accounting_version` 2: numerator and interval are the same stage (version 1 divided usage
    tokens by an interval starting at the first content event)."""
    rec = {"level": level, "requests": len(burst), "server_decode_tok_s_per_request": [], "done_matched": 0, "attribution": "exact", "attribution_reasons": [], "within_burst_ties": 0,
           "saturation_window_s": None, "tokens_in_saturation_window": None, "aggregate_tok_s_in_saturation_window": None, "overlap": None, "accounting_version": 3}
    if attribution is None:
        if done and len(done) != len(burst):
            attribution = {"attribution": "ambiguous", "reasons": [f"{len(done)} done lines for {len(burst)} requests: the whole cell's list cannot be matched per burst; match the cell once (match_cell)"]}
        else:
            cell = ta.match_cell(burst, done)
            names = {ta.cohort_name(r) for r in burst} - {None}
            if len(names) == 1:
                attribution, matched = cell["cohorts"][names.pop()], cell["matches"]
            else:                                           # not one burst cohort: judged on its own request statuses
                st = [cell["status"].get(r["key"]) for r in burst if r.get("ok")]
                attribution = {"attribution": "ambiguous" if "ambiguous" in st else ("incomplete" if "missing" in st and done else ("no_server_evidence" if not done else "exact")),
                               "reasons": sorted({x for v in cell["reasons"].values() for x in v})}
                matched = cell["matches"]
    elif matched is None:
        matched = {}
    att = attribution["attribution"]
    rec.update(attribution=att, attribution_reasons=list(attribution.get("reasons", [])), within_burst_ties=attribution.get("within_burst_ties", 0))
    if att in ("ambiguous", "incomplete"):
        return rec                                          # fail closed: no rate rests on a guessed or absent line
    m = matched if att == "exact" else {}
    rec["done_matched"] = len(m)
    ok = [r for r in burst if r.get("ok") and r["stamps"]]
    if len(ok) != len(burst) or not ok:
        rec["server_decode_tok_s_per_request"] = [d["decode_tok_s"] for d in m.values()]
        return rec
    b = ta.burst_account(_accounts(burst, done, m), level)
    rec.update(server_decode_tok_s_per_request=b["server_decode_tok_s_per_request"], saturation_window_s=b["saturation_window_s"], tokens_in_saturation_window=b["tokens_in_saturation_window"],
               aggregate_tok_s_in_saturation_window=b["aggregate_tok_s"], overlap=b["overlap"], bases=b["bases"], decode_union_s=b["decode_union_s"])
    return rec
def burst_requests(pattern: str, level: int, rep: int, seed: int, workloads=WORKLOADS) -> list[tuple[str, list[dict], int]]:
    """(item, messages, max_new) for each client of one burst: decode = short prompts, long outputs; arrival = the F-06 mix in its seeded order."""
    if pattern == "decode":
        return [(f"decode-{(rep * level + i) % len(DECODE_PROMPTS)}", [{"role": "user", "content": DECODE_PROMPTS[(rep * level + i) % len(DECODE_PROMPTS)]}], DECODE_MAX_NEW)
                for i in range(level)]
    if pattern == "conc":
        # Campaign H: the same prompt and token budget for sequence i at every level and repeat (decode prompt i, DECODE_MAX_NEW), so the per-sequence context is matched across levels
        return [(f"decode-{i % len(DECODE_PROMPTS)}", [{"role": "user", "content": DECODE_PROMPTS[i % len(DECODE_PROMPTS)]}], DECODE_MAX_NEW) for i in range(level)]
    if pattern != "arrival":
        raise ValueError(f"burst pattern {pattern!r} is not decode, conc or arrival")
    out = []
    for i in range(level):
        item = agent_schedule(seed, i)[rep]["item"]
        msgs, mx = request_for(item, workloads)
        out.append((item, msgs, mx))
    return out
def run_bursts(base_url: str, pattern: str, levels: list[int], repeats: int, seed: int, workloads=WORKLOADS, stream=sbc.stream_chat, gap_s: float = 2.0) -> list[dict]:
    """Synchronized bursts: all clients of a burst wait on one barrier, then submit; the next burst starts after the last reply. Records carry level and burst."""
    recs = []
    for level in levels:
        for rep in range(repeats):
            reqs = burst_requests(pattern, level, rep, seed, workloads)
            bar = threading.Barrier(level)
            got: list[dict] = []
            lock = threading.Lock()
            def client(i, item, msgs, mx, level=level, rep=rep, bar=bar, got=got):
                bar.wait()
                raw = stream(base_url, msgs, mx)
                m = sbc.request_metrics(raw)
                r = {"agent": i, "level": level, "burst": rep, "item": item, "key": f"L{level}:{rep}:{i}", "t_submit": raw["t_submit"], "t_end": raw["t_end"],
                     "stamps": raw["stamps"], "completion_tokens": m["completion_tokens"], "prompt_tokens": m["prompt_tokens"], "finish_reason": m["finish_reason"],
                     "ok": m["counts_valid"], "error": m["error"], "text": raw["text"]}
                with lock:
                    got.append(r)
            th = [threading.Thread(target=client, args=(i, *q), daemon=True) for i, q in enumerate(reqs)]
            for t in th:
                t.start()
            for t in th:
                t.join(timeout=1800)
            recs += sorted(got, key=lambda r: r["agent"])
            time.sleep(gap_s)
    return recs
def width_fraction(draft_log_text: str) -> dict:
    import spec_counters as sc
    d = sc.parse_draft_log(draft_log_text)
    wh = d["width_hist"]
    total = sum(wh.values())
    wide = sum(v for t, v in wh.items() if t > 1)
    return {"windows": total, "wider_than_1": wide, "fraction": wide / total if total else None, "width_hist": {str(t): v for t, v in wh.items()}}
def cell_status(width: dict | None, speculative: bool) -> str:
    if not speculative:
        return "non_speculative_arm"
    if width is None or width["fraction"] is None:
        return "width_fraction_unknown"
    return "not_speculative_concurrency" if width["fraction"] < SPECULATIVE_WIDTH_MIN else "speculative_concurrency"
# ---------------------------------------------------------------- the run
def run_load(base_url: str, agents: int, seed: int, warmup: float, measure: float, drain: float, workloads=WORKLOADS, stream=sbc.stream_chat, think_scale: float = 1.0):
    """Runs the agents; returns (records, (w0, w1), wall_s). Times are time.monotonic()."""
    t_start = time.monotonic()
    w0, w1 = t_start + warmup, t_start + warmup + measure
    stop_submit = w1
    recs: list[dict] = []
    lock = threading.Lock()
    def agent_loop(a: int):
        seq = agent_schedule(seed, a)
        i = 0
        while time.monotonic() < stop_submit:
            step = seq[i % len(seq)]
            i += 1
            msgs, mx = request_for(step["item"], workloads)
            raw = stream(base_url, msgs, mx)
            m = sbc.request_metrics(raw)
            rec = {"agent": a, "seq": i, "item": step["item"], "key": f"{a}:{i}", "t_submit": raw["t_submit"], "t_end": raw["t_end"], "stamps": raw["stamps"],
                   "completion_tokens": m["completion_tokens"], "prompt_tokens": m["prompt_tokens"], "finish_reason": m["finish_reason"], "ok": m["counts_valid"],
                   "error": m["error"], "text": raw["text"]}
            with lock:
                recs.append(rec)
            end = time.monotonic() + step["think_s"] * think_scale
            while time.monotonic() < min(end, stop_submit):
                time.sleep(0.01)
    threads = [threading.Thread(target=agent_loop, args=(a,), daemon=True) for a in range(agents)]
    for th in threads:
        th.start()
    for th in threads:
        th.join(timeout=warmup + measure + drain + 600)
    return recs, (w0, w1), time.monotonic() - t_start
def grade_requests(recs: list[dict], w0: float, w1: float) -> dict:
    """{key: passed} for the graded requests submitted in the window (checkers run after the load, so they never compete with it for the CPU)."""
    tasks = {t["id"]: t for t in te.all_tasks()}
    out = {}
    for r in recs:
        if w0 <= r["t_submit"] < w1 and r.get("ok") and r["item"] in tasks:
            out[r["key"]] = bool(te.CHECKERS[tasks[r["item"]]["kind"]](r["text"], tasks[r["item"]])["pass"])
    return out
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--agents", type=int, default=6)
    ap.add_argument("--seed", type=int, default=20260101)
    ap.add_argument("--warmup", type=float, default=30.0)
    ap.add_argument("--measure", type=float, default=240.0)
    ap.add_argument("--drain", type=float, default=30.0)
    ap.add_argument("--draft-log")
    ap.add_argument("--speculative", action="store_true", help="the arm speculates: apply the width-fraction guard")
    ap.add_argument("--workloads", default=str(WORKLOADS))
    ap.add_argument("--burst", help="GRIDLOCK synchronized bursts instead of the sustained loop: decode, arrival, or a comma list run in order on one server")
    ap.add_argument("--levels", default="1,2,4,6")
    ap.add_argument("--repeats", type=int, default=2)
    ap.add_argument("--profiled-server-argv0", help="the server runs under a profiler wrapper (nsys profile --kill=none ... -- SERVER): stop it explicitly by signalling this executable, "
                                                   "not the wrapper, and record the lifecycle (profiler_lifecycle.py); needs --capture-delay and --capture-duration")
    ap.add_argument("--capture-delay", type=float)
    ap.add_argument("--capture-duration", type=float)
    ap.add_argument("--trace-outputs", default="", help="comma list of trace files the profiler must have written (.nsys-rep, .sqlite)")
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = []
    if "--" in argv:
        i = argv.index("--")
        argv, cmd = argv[:i], argv[i + 1:]
    a = ap.parse_args(argv)
    if a.agents < 1 or a.measure <= 0:
        print("agent_load: --agents and --measure must be positive", file=sys.stderr)
        return 2
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    proc = None
    if cmd:
        from server_regress.client import ServerProc  # noqa: F401  (kept importable for callers that patch it)
        if a.profiled_server_argv0:
            if a.capture_delay is None or a.capture_duration is None:
                print("agent_load: --profiled-server-argv0 needs --capture-delay and --capture-duration", file=sys.stderr)
                return 2
            import profiler_lifecycle as plc
            proc = plc.ProfiledServerProc(cmd, a.base_url, str(out / "server"), a.profiled_server_argv0, delay_s=a.capture_delay, duration_s=a.capture_duration,
                                          outputs=[x for x in a.trace_outputs.split(",") if x])
        else:
            import proc_scope                       # FOXFIRE FLIGHTCHECK: the server runs in an owned process group; the next cell starts only when it is gone
            proc = proc_scope.OwnedServer(cmd, a.base_url, str(out / "server"))
        if not proc.start():
            print(json.dumps({"server": "did not become healthy", "stop": proc.stop()}))
            return 1
    if a.burst:
        levels = [int(x) for x in a.levels.split(",")]
        patterns = a.burst.split(",")
        if not all(p in ("decode", "conc", "arrival") for p in patterns):
            print(f"agent_load: --burst must be decode, conc, arrival or a comma list of them, not {a.burst!r}", file=sys.stderr)
            if proc:
                proc.stop()
            return 2
        t0 = time.monotonic()
        recs = []
        try:
            for pat in patterns:
                got = run_bursts(a.base_url, pat, levels, a.repeats, a.seed, pathlib.Path(a.workloads))
                recs += [dict(r, pattern=pat, key=f"{pat}:{r['key']}") for r in got]
        finally:
            stop = proc.stop() if proc else None
        so = out / "server.stdout"
        done = server_done(so.read_text(errors="replace")) if so.exists() else []
        cell = ta.match_cell(recs, done)                    # once per cell, one to one; each burst reads only its own cohort's lines
        bursts = []
        for pat in patterns:
            for L in levels:
                for b in range(a.repeats):
                    members = [r for r in recs if r["pattern"] == pat and r["level"] == L and r["burst"] == b]
                    name = f"{pat}:{L}:{b}"
                    bursts.append(dict(burst_metrics(members, done, L, matched=cell["cohort_matches"].get(name, {}),
                                                     attribution=cell["cohorts"].get(name, {"attribution": "no_server_evidence", "reasons": ["no completed request"]})), pattern=pat, burst=b))
        w0 = min((r["t_submit"] for r in recs), default=t0)
        w1 = max((r["t_end"] for r in recs), default=t0)
        draft = None
        if a.draft_log and pathlib.Path(a.draft_log).exists():
            import spec_counters as sc
            draft = sc.parse_draft_log(pathlib.Path(a.draft_log).read_text(errors="replace"))
        dg = done_gate(recs, done, proc is not None, so.exists(), so.read_text(errors="replace") if so.exists() else None)
        rep = {"pattern": a.burst, "levels": levels, "repeats": a.repeats, "bursts": bursts, "separated": separated_metrics(recs, done, w0, w1 + 1e-9, max(levels), draft),
               "server_stop": stop, "done_lines": len(done), "unmatched_done_lines": len(cell["unmatched_done"]), "seed": a.seed, "done_gate": dg,
               "server_identity": ({k: proc.provenance.get(k) for k in ("cell", "cell_id", "identity_verified", "identity_issues", "refused", "supervisor_pid", "pgid")} if proc is not None else None)}
        norm = [{k: (round(v - t0, 4) if k in ("t_submit", "t_end") else ([round(x - t0, 4) for x in v] if k == "stamps" else v)) for k, v in r.items() if k != "text"} for r in recs]
        (out / "requests.json").write_text(json.dumps(norm, indent=1) + "\n")
        if a.profiled_server_argv0 and proc is not None:
            import profiler_lifecycle as plc
            lc = dict(proc.lifecycle, client_t0=t0 - proc.t0)
            (out / "lifecycle.json").write_text(json.dumps(lc, indent=1, sort_keys=True) + "\n")
            rep["profiler_lifecycle"] = plc.evaluate(lc, norm, expected=sum(levels) * a.repeats * len(patterns), level=max(levels), stdout_path=out / "server.stdout")
        (out / "report.json").write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n")
        print(json.dumps({"pattern": a.burst, "bursts": len(bursts), "done_lines": len(done)}, sort_keys=True))
        ok = all(r.get("ok") for r in recs) and len(recs) == sum(levels) * a.repeats * len(patterns)
        if dg["result"] == "fail":
            print(f"agent_load: server-done-line gate fail: {'; '.join(dg['reasons'])}", file=sys.stderr)
            ok = False
        return 0 if ok else 1
    try:
        recs, (w0, w1), wall = run_load(a.base_url, a.agents, a.seed, a.warmup, a.measure, a.drain, pathlib.Path(a.workloads))
    finally:
        stop = proc.stop() if proc else None
    passed = grade_requests(recs, w0, w1)
    rep = compute_metrics(recs, a.agents, w0, w1, wall, passed)
    width = None
    if a.draft_log and pathlib.Path(a.draft_log).exists():
        width = width_fraction(pathlib.Path(a.draft_log).read_text(errors="replace"))
    rep.update({"width": width, "cell_status": cell_status(width, a.speculative), "agents": a.agents, "seed": a.seed, "phases_s": {"warmup": a.warmup, "measure": a.measure, "drain": a.drain},
                "server_stop": stop, "task_set": graded_ids() + list(NOVEL_ITEMS)})
    so = out / "server.stdout"
    so_text = so.read_text(errors="replace") if so.exists() else None
    rep["done_gate"] = done_gate(recs, server_done(so_text) if so_text is not None else [], proc is not None, so.exists(), so_text)
    if so.exists():
        import spec_counters as sc
        draft = sc.parse_draft_log(pathlib.Path(a.draft_log).read_text(errors="replace")) if a.draft_log and pathlib.Path(a.draft_log).exists() else None
        rep["separated"] = separated_metrics(recs, server_done(so.read_text(errors="replace")), w0, w1, a.agents, draft)
    t0 = w0 - a.warmup
    (out / "requests.json").write_text(json.dumps([{k: (round(v - t0, 4) if k in ("t_submit", "t_end") else ([round(x - t0, 4) for x in v] if k == "stamps" else v)) for k, v in r.items() if k != "text"}
                                                  for r in recs], indent=1) + "\n")
    (out / "report.json").write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n")
    print(json.dumps({k: rep[k] for k in ("aggregate_tok_s", "jain_fairness", "validated_tasks_per_gpu_hour", "cell_status", "requests_counted")}, sort_keys=True))
    if rep["done_gate"]["result"] == "fail":
        print(f"agent_load: server-done-line gate fail: {'; '.join(rep['done_gate']['reasons'])}", file=sys.stderr)
        return 1
    return 0 if all(v > 0 for v in rep["requests_per_agent"].values()) else 1
if __name__ == "__main__":
    sys.exit(main())
