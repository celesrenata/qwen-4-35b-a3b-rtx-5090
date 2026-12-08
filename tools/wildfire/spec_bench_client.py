#!/usr/bin/env python3
"""FIREBREAK speculation benchmark client (CPU side; talks to a server it is given or starts as a child; never starts an engine on its own).
Drives ONE server over a workload list sequentially, one request at a time, streaming /v1/chat/completions (temperature 0). Per request it records the
actual prompt and completion token counts (the server's `usage`; a request without usage is `counts_valid: false`, never estimated), TTFT, the decode
rate from the first to the last token event, the finish reason, the completion text, and, with --done-log, the server's `DONE` line (engine decode ms,
drafts accepted and offered, windows) matched in order. Nothing is averaged here; spec_report.py aggregates.
  spec_bench_client.py --base-url URL --workloads DIR --arm NAME --out FILE [--label 8K] [--classes a,b] [--items id,id] [--done-log FILE]
                       [--draft-log FILE] [-- SERVER_COMMAND]     (with a command the server is a child: started, waited for /health, stopped with SIGINT)
Exit: 0 when every request completed with valid counts; 1 otherwise (the record is still written); 2 on bad usage."""
from __future__ import annotations
import argparse
import http.client
import json
import os
import pathlib
import sys
import time
import urllib.parse
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_spec_workloads as gw  # noqa: E402
def parse_sse(lines) -> dict:
    """`lines` yields (monotonic_time, text_line). Returns {stamps: [t of each content event], text, usage, finish_reason}."""
    stamps, parts, usage, finish = [], [], None, None
    for t, line in lines:
        if not line.startswith("data:") or line.strip() == "data: [DONE]":
            continue
        try:
            doc = json.loads(line[5:])
        except ValueError:
            continue
        if doc.get("usage"):
            usage = doc["usage"]
        for ch in doc.get("choices") or []:
            piece = (ch.get("delta") or {}).get("content") or ch.get("text")
            if piece:
                stamps.append(t)
                parts.append(piece)
            if ch.get("finish_reason"):
                finish = ch["finish_reason"]
    return {"stamps": stamps, "text": "".join(parts), "usage": usage, "finish_reason": finish}
def stream_chat(base_url: str, msgs: list[dict], max_tokens: int, timeout: float = 1800.0) -> dict:
    """One streaming request. Times are time.monotonic(); never raises on a transport error (it is recorded in `error`)."""
    u = urllib.parse.urlparse(base_url)
    rec: dict = {"t_submit": time.monotonic(), "status": None, "error": None}
    c = http.client.HTTPConnection(u.hostname or "127.0.0.1", u.port or 80, timeout=timeout)
    try:
        body = {"messages": msgs, "max_tokens": max_tokens, "temperature": 0, "stream": True, "stream_options": {"include_usage": True}}
        c.request("POST", "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
        r = c.getresponse()
        rec["status"] = r.status
        if r.status != 200:
            rec["error"] = f"HTTP {r.status}: {r.read()[:200]!r}"
            parsed = {"stamps": [], "text": "", "usage": None, "finish_reason": None}
        else:
            def lines():
                while True:
                    ln = r.readline()
                    if not ln:
                        return
                    yield time.monotonic(), ln.decode("utf-8", "replace").strip()
            parsed = parse_sse(lines())
    except (OSError, http.client.HTTPException) as e:
        rec["error"] = repr(e)[:200]
        parsed = {"stamps": [], "text": "", "usage": None, "finish_reason": None}
    finally:
        c.close()
    rec["t_end"] = time.monotonic()
    rec.update(parsed)
    return rec
def request_metrics(rec: dict) -> dict:
    """TTFT, decode rate and the actual counts of one stream record."""
    st = rec["stamps"]
    usage = rec.get("usage") or {}
    ptok, ctok = usage.get("prompt_tokens"), usage.get("completion_tokens")
    out = {"status": rec["status"], "error": rec["error"], "finish_reason": rec["finish_reason"], "elapsed_s": rec["t_end"] - rec["t_submit"],
           "prompt_tokens": ptok, "completion_tokens": ctok, "content_events": len(st),
           "counts_valid": isinstance(ptok, int) and isinstance(ctok, int) and ptok > 0 and ctok > 0 and rec["status"] == 200 and rec["error"] is None}
    out["ttft_s"] = (st[0] - rec["t_submit"]) if st else None
    if st and len(st) > 1 and isinstance(ctok, int) and ctok > 1 and st[-1] > st[0]:
        # one event may carry several tokens in a speculative round; the rate uses the server's completion count over the first-to-last event span
        # UNCORRECTED client rate: usage tokens (reasoning included, never streamed) over the span of the content events, about twice the server rate for a thinking model.
        # Consumers prefer `engine_decode_tok_s` (the server's committed-token rate, attach_done); see throughput_accounting.py
        out["decode_tok_s"] = (ctok - 1) / (st[-1] - st[0])
    else:
        out["decode_tok_s"] = None
    out["decode_tok_s_basis"] = "client_event_span_usage_tokens_uncorrected"
    return out
def load_items(workloads: pathlib.Path, label=None, classes=None, ids=None, include_unscheduled=False) -> list[dict]:
    index = json.loads((workloads / "workloads.json").read_text())["items"]
    out = []
    for iid, e in index.items():
        if ids and iid not in ids:
            continue
        if label and e["label"] != label:
            continue
        if classes and e["cls"] not in classes:
            continue
        if not e["scheduled"] and not (ids and iid in ids) and not include_unscheduled:
            continue
        out.append(e)
    return out
def run_items(base_url: str, items: list[dict], arm: str, stream=stream_chat, settle_s: float = 0.0) -> list[dict]:
    recs = []
    for e in items:
        msgs = gw.messages_for(e["recipe"])
        if gw.messages_sha256(msgs) != e["messages_sha256"]:
            recs.append({"id": e["id"], "arm": arm, "error": "messages hash differs from workloads.json (the generator changed)", "counts_valid": False})
            continue
        raw = stream(base_url, msgs, e["max_new"])
        m = request_metrics(raw)
        exp = e["n_prompt_tokens"]
        rec = {"id": e["id"], "cls": e["cls"], "label": e["label"], "k": e["k"], "copy_heavy": e["copy_heavy"], "arm": arm, "max_new": e["max_new"],
               "expected_prompt_tokens": exp, **m, "completion_text": raw["text"]}
        # the server's chat template may differ from the encoder's; a large gap makes the context label wrong and is reported, not hidden
        rec["prompt_tokens_deviation"] = (m["prompt_tokens"] - exp) / exp if m["prompt_tokens"] else None
        recs.append(rec)
        if settle_s:
            time.sleep(settle_s)
    return recs
def attach_done(recs: list[dict], done_text: str) -> None:
    """Match the server's DONE lines to the requests in order; a count mismatch leaves every record without a DONE (never a shifted match)."""
    import spec_counters as sc
    done = sc.parse_done_lines(done_text)
    ok = [r for r in recs if "counts_valid" in r and r.get("status") == 200]
    if len(done) != len(ok):
        for r in recs:
            r["done_matched"] = False
        return
    for r, d in zip(ok, done):
        r["done_matched"] = d["generated"] == r["completion_tokens"]
        r["done"] = d
        if d.get("format") == "server":
            r["engine_decode_tok_s"] = d["decode_tok_s"]      # the printed rate; the server prints no decode milliseconds
        elif d.get("decode_ms"):
            r["engine_decode_tok_s"] = d["generated"] / (d["decode_ms"] / 1000.0)
RECONCILE_TOL = 0.15      # server rate and the client-clock rate agree when within 15 percent (throughput_accounting.RATE_TOL's order)
def throughput_record(rec: dict) -> dict:
    """BREAKOUT evidence fix (directive section 8): the four quantities kept apart, with their bases. The uncorrected client `decode_tok_s` (usage tokens over the content-event
    span, reasoning tokens counted but never streamed) is NOT a decode rate. Reported instead: the server's committed-token decode rate (the `done` line), an independently
    reconciled rate from the client clock (generated tokens over request wall time minus the server's prefill/first-token time, canonical interval of
    throughput_accounting.account_request), the request wall time and the total generated tokens (server done line when matched, else usage)."""
    import throughput_accounting as ta
    wall = rec.get("elapsed_s")
    done = rec.get("done") if rec.get("done_matched") else None
    out = {"generated_tokens": done["generated"] if done else rec.get("completion_tokens"), "generated_source": "server_done_line" if done else "usage_completion_tokens",
           "request_wall_s": wall, "server_decode_tok_s": done["decode_tok_s"] if done else None, "reconciled_decode_tok_s": None, "reconciliation": "no server done line: nothing to reconcile",
           "client_decode_tok_s_uncorrected": rec.get("decode_tok_s"), "client_decode_basis": rec.get("decode_tok_s_basis")}
    if done and isinstance(wall, (int, float)) and wall > 0:
        acc = ta.account_request({"t_submit": 0.0, "t_end": float(wall), "stamps": [], "completion_tokens": rec.get("completion_tokens"), "prompt_tokens": rec.get("prompt_tokens"),
                                  "finish_reason": rec.get("finish_reason")}, done)
        lo, hi = acc["decode_interval"]
        window = float(wall) - done["ttft_s"]
        out.update(canonical_basis=acc["basis"], canonical_decode_interval_s=hi - lo, unaccounted_s=acc.get("unaccounted_s"), flags=acc["flags"])
        if window > 0:
            out["reconciled_decode_tok_s"] = out["generated_tokens"] / window
            sv = out["server_decode_tok_s"]
            agree = bool(sv) and abs(out["reconciled_decode_tok_s"] - sv) <= RECONCILE_TOL * sv
            out["reconciliation"] = "agrees with the server rate within 15 percent" if agree else "DISAGREES with the server rate: queueing, cold initialization or delivery gaps are inside the client window"
    return out
def done_gate(recs: list[dict], server_expected: bool, done_text: str | None) -> dict:
    """server-done-line gate (pass / fail / inconclusive / not_applicable): every valid request needs its own server DONE line with the delivered token count equal to the client's usage."""
    if not server_expected:
        return {"gate": "server-done-line", "result": "not_applicable", "reasons": ["no server command: the done lines are not this run's evidence"]}
    valid = [r for r in recs if r.get("counts_valid")]
    if done_text is None:
        return {"gate": "server-done-line", "result": "inconclusive", "reasons": ["the server stdout was not collected: absent evidence, not a negative"], "requests": len(valid)}
    if "[server]" not in done_text:
        return {"gate": "server-done-line", "result": "inconclusive", "reasons": ["the stdout carries no `[server]` line: it is not a basalt server's output (a stand-in server has no done lines)"], "requests": len(valid)}
    if not valid:
        return {"gate": "server-done-line", "result": "inconclusive", "reasons": ["no valid request: nothing to account"], "requests": 0}
    bad = [r["id"] for r in valid if not r.get("done_matched")]
    return {"gate": "server-done-line", "result": "pass" if not bad else "fail", "requests": len(valid), "unmatched_ids": bad,
            "reasons": [f"{len(bad)} of {len(valid)} requests have no matching `[server] sN done` line (missing line, a count of lines different from the requests, or delivered tokens differ from usage): {bad[:6]}"] if bad else []}
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--workloads", required=True)
    ap.add_argument("--arm", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--label")
    ap.add_argument("--classes")
    ap.add_argument("--items")
    ap.add_argument("--done-log")
    ap.add_argument("--draft-log")
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = []
    if "--" in argv:
        i = argv.index("--")
        argv, cmd = argv[:i], argv[i + 1:]
    a = ap.parse_args(argv)
    items = load_items(pathlib.Path(a.workloads), a.label, set(a.classes.split(",")) if a.classes else None, set(a.items.split(",")) if a.items else None)
    if not items:
        print("spec_bench_client: no workload items selected", file=sys.stderr)
        return 2
    proc = None
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if cmd:
        import proc_scope                           # FOXFIRE FLIGHTCHECK: owned process group, verified identity of the listener, bounded stop with scoped escalation
        proc = proc_scope.OwnedServer(cmd, a.base_url, str(out.parent / (out.stem + ".server")))
        if not proc.start():
            print(json.dumps({"server": "did not become healthy", "stop": proc.stop()}))
            return 1
    try:
        recs = run_items(a.base_url, items, a.arm)
    finally:
        stop = proc.stop() if proc else None
    done_log = a.done_log or (str(out.parent / (out.stem + ".server.stdout")) if cmd else None)     # the server's stdout carries the DONE lines
    if done_log and pathlib.Path(done_log).exists():
        attach_done(recs, pathlib.Path(done_log).read_text(errors="replace"))
    for r in recs:
        if r.get("counts_valid"):
            r["throughput"] = throughput_record(r)
    dg = done_gate(recs, proc is not None, pathlib.Path(done_log).read_text(errors="replace") if done_log and pathlib.Path(done_log).exists() else None)
    doc = {"done_gate": dg, "arm": a.arm, "base_url": a.base_url, "n_items": len(items), "server_stop": stop, "requests": recs,
           "draft_log": a.draft_log, "note": "per-request records; spec_report.py aggregates them"}
    out.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    bad = [r["id"] for r in recs if not r.get("counts_valid")]
    print(json.dumps({"arm": a.arm, "requests": len(recs), "counts_invalid": bad}, sort_keys=True))
    if dg["result"] == "fail":                         # inconclusive is recorded in bench.json and read by runtime_gates; only a contradiction stops the plan
        print(f"spec_bench_client: server-done-line gate fail: {'; '.join(dg['reasons'])}", file=sys.stderr)
        return 1
    return 0 if not bad else 1
if __name__ == "__main__":
    sys.exit(main())
