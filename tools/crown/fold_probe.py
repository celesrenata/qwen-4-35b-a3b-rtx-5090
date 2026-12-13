#!/usr/bin/env python3
"""#2434 validation probes (CROWN up3 FEAT-003): logprob parity and cancellation of short requests, against one engine (batched DFlash2, default prompt cache).
  run      boot the engine, then
             logprob  K distinct short prompts (about 48 tokens), greedy, logprobs top 2, 40 tokens: alone, then all K together (folded reads),
                      then alone again. Each record: token ids' text, logprob and top-2 list per generated token.
             cancel   ROUNDS bursts of N short prompts released together; a random half is abandoned (socket closed) 0..60 ms after sending, i.e. while
                      its read and its turn-checkpoint snapshot are in flight; the survivors' replies must equal the same prompt run alone before the
                      storm, and every survivor must be complete (identity_guard); the server must stay up and answer afterwards.
           probe.json holds the records and the engine's own evidence (cancelled summaries, crash lines, error lines).
  compare  CTL.json NEW.json: tokens equal and logprobs within 1e-6, or a token divergence at a near tie (the control's top-2 gap below NEAR_TIE).
  grade    PROBE.json: the cancellation verdict of one engine.
Standard library only."""
import argparse
import hashlib
import http.client
import json
import random
import re
import socket
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "mtbench"))
import identity_guard as IG  # noqa: E402
import short_burst as SB  # noqa: E402
TOL = 1e-6
NEAR_TIE = 0.05   # nats between the top two logprobs below which a different pick is not a defect
CRASH = SB.CRASH
CANCELLED = re.compile(r"\(cancelled\)")
def post(port, body, timeout=600):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        c.request("POST", "/v1/chat/completions", json.dumps(body), {"Content-Type": "application/json"})
        r = c.getresponse()
        raw = r.read()
        if r.status != 200:
            return {"error": True, "status": r.status, "body": raw.decode(errors="replace")[:200]}
        return json.loads(raw)
    except (OSError, http.client.HTTPException, ValueError) as e:
        return {"error": True, "status": None, "body": repr(e)[:200]}
    finally:
        c.close()
def ask(port, prompt, max_tokens, logprobs=False):
    body = {"messages": [{"role": "user", "content": prompt}], "temperature": 0, "max_tokens": max_tokens, "reasoning_effort": "none", "stream": False}
    if logprobs:
        body.update(logprobs=True, top_logprobs=2)
    d = post(port, body)
    if d.get("error"):
        return d
    c = d["choices"][0]
    text = c["message"].get("content") or ""
    u = d.get("usage") or {}
    rec = {"text": text, "sha": hashlib.sha256(text.encode()).hexdigest(), "finish_reason": c.get("finish_reason"), "completion_tokens": u.get("completion_tokens"),
           "prompt_tokens": u.get("prompt_tokens")}
    if logprobs:
        rec["lp"] = [{"token": e.get("token"), "logprob": e.get("logprob"),
                      "top": [(x.get("token"), x.get("logprob")) for x in (e.get("top_logprobs") or [])]} for e in ((c.get("logprobs") or {}).get("content") or [])]
    return rec
def abandon(port, prompt, delay):
    body = json.dumps({"messages": [{"role": "user", "content": prompt}], "temperature": 0, "max_tokens": 64, "reasoning_effort": "none", "stream": True}).encode()
    try:
        sk = socket.create_connection(("127.0.0.1", port), timeout=5)
        sk.sendall(b"POST /v1/chat/completions HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\nContent-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body)
        time.sleep(delay)
        sk.close()
        return {"delay": delay, "closed": True}
    except OSError as e:
        return {"delay": delay, "closed": False, "error": repr(e)}
def par(fn, items):
    out = [None] * len(items)
    def one(i):
        out[i] = fn(items[i])
    ths = [threading.Thread(target=one, args=(i,)) for i in range(len(items))]
    for t in ths:
        t.start()
    for t in ths:
        t.join()
    return out
def compare_lp(a, b):
    """one prompt's logprob records of two runs -> (verdict, note). verdict in same, near_tie, tokens_differ, logprob_differs, incomplete"""
    wa, wb = IG.why(a), IG.why(b)
    if wa or wb:
        return "incomplete", f"{wa} / {wb}"
    la, lb = a.get("lp") or [], b.get("lp") or []
    if not la or not lb:
        return "incomplete", "no logprob content"
    worst = 0.0
    for k, (x, y) in enumerate(zip(la, lb)):
        if x["token"] != y["token"]:
            tops = sorted((t[1] for t in x["top"] if t[1] is not None), reverse=True)
            gap = (tops[0] - tops[1]) if len(tops) >= 2 else None
            if gap is not None and gap < NEAR_TIE:
                return "near_tie", f"token {k} differs ({x['token']!r} vs {y['token']!r}) at a top-2 gap of {gap:.4f}"
            return "tokens_differ", f"token {k} differs ({x['token']!r} vs {y['token']!r}), gap {gap}"
        if x["logprob"] is not None and y["logprob"] is not None:
            worst = max(worst, abs(x["logprob"] - y["logprob"]))
    if len(la) != len(lb):
        return "tokens_differ", f"{len(la)} vs {len(lb)} tokens"
    return ("same", f"max |dlogprob| {worst:.2e}") if worst <= TOL else ("logprob_differs", f"max |dlogprob| {worst:.2e}")
def compare(ctl, new):
    rows, bad = [], []
    for phase in ("solo_before", "together", "solo_after"):
        for i, (a, b) in enumerate(zip(ctl["logprob"][phase], new["logprob"][phase])):
            v, note = compare_lp(a, b)
            rows.append({"phase": phase, "prompt": i, "verdict": v, "note": note})
            if v in ("incomplete", "tokens_differ", "logprob_differs"):
                bad.append(f"{phase}[{i}] {v}: {note}")
    # the new engine's folded (together) run must also agree with its own solo run
    for i, (a, b) in enumerate(zip(new["logprob"]["solo_before"], new["logprob"]["together"])):
        v, note = compare_lp(a, b)
        rows.append({"phase": "new solo vs together", "prompt": i, "verdict": v, "note": note})
        if v in ("incomplete", "tokens_differ", "logprob_differs"):
            bad.append(f"new solo vs together [{i}] {v}: {note}")
    n = len(ctl["logprob"]["solo_before"])
    return {"rows": rows, "bad": bad, "prompts": n, "verdict": "pass" if not bad and rows else "fail"}
def grade(rec):
    bad = []
    if not rec.get("up"):
        bad.append("server did not come up")
    ev = rec.get("evidence", {})
    if ev.get("crash"):
        bad.append(f"crash lines: {ev['crash'][:2]}")
    if ev.get("err_lines"):
        bad.append(f"engine error lines: {ev['err_lines'][:2]}")
    if rec.get("server_alive_at_end") is False:
        bad.append("server exited before the end")
    if ev.get("abandoned", 0) < 1:
        bad.append("no request was abandoned")
    if ev.get("cancelled_lines", 0) < 1:
        bad.append("the engine log shows no (cancelled) request summary: no abandoned request reached the engine's read")
    if not rec.get("survivors"):
        bad.append("no survivor records")
    for s in rec.get("survivors", []):
        w = IG.why(s)
        if w:
            bad.append(f"survivor {s.get('name')} incomplete: {w}")
        elif not s.get("sha") or s["sha"] != s.get("solo"):
            bad.append(f"survivor {s.get('name')} differs from its solo run")
    w = IG.why(rec.get("after") or {})
    if w:
        bad.append(f"post-storm request incomplete: {w}")
    return ("fail" if bad else "pass"), bad
def run(a):
    import runner as RN
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    ns = SimpleNamespace(engine=a.engine, pack=a.pack, serve_py=a.serve_py, port=a.port, server_args=a.server_args, server_arg=[], prof=a.prof, env=a.env or [], boot_timeout=2400)
    s = RN.Server(ns, out)
    rec = {"engine": a.engine, "label": a.label, "cmd": s.cmd, "up": s.up, "survivors": [], "rounds": []}
    try:
        if s.up:
            port = a.port
            prompts = [SB.make_prompt(i, "fold-parity") for i in range(a.k)]   # the same text for both engines
            ask(port, "warm up the engine", 8)
            lp = {"solo_before": [ask(port, p, a.lp_tokens, True) for p in prompts]}
            lp["together"] = par(lambda p: ask(port, p, a.lp_tokens, True), prompts)
            lp["solo_after"] = [ask(port, p, a.lp_tokens, True) for p in prompts]
            rec["logprob"] = lp
            # cancellation storm
            surv = [SB.make_prompt(100 + i, "fold-survivor") for i in range(a.survivors)]
            solo = {p: ask(port, p, a.cancel_tokens) for p in surv}
            rng = random.Random(2434)
            abandoned = 0
            for rnd in range(a.rounds):
                victims = [SB.make_prompt(200 + 31 * rnd + i, f"fold-victim-{rnd}") for i in range(a.victims)]
                delays = [rng.random() * 0.06 for _ in victims]
                with_surv = [("s", p) for p in surv] + [("v", (p, d)) for p, d in zip(victims, delays)]
                res = par(lambda it: ask(port, it[1], a.cancel_tokens) if it[0] == "s" else abandon(port, it[1][0], it[1][1]), with_surv)
                abandoned += sum(1 for r, it in zip(res, with_surv) if it[0] == "v" and r.get("closed"))
                for r, it in zip(res, with_surv):
                    if it[0] == "s":
                        rec["survivors"].append(dict(r, name=f"r{rnd}.{surv.index(it[1])}", solo=solo[it[1]].get("sha")))
                time.sleep(0.5)
            for p in surv:
                rec["survivors"].append(dict(ask(port, p, a.cancel_tokens), name="solo_after", solo=solo[p].get("sha")))
            rec["after"] = ask(port, "Say hello in one short sentence.", 24)
            rec["abandoned"] = abandoned
        rec["server_alive_at_end"] = s.p.poll() is None
    finally:
        s.stop()
    log = s.log()
    rec["server_rc"] = s.rc
    rec["evidence"] = {"crash": [m.group(0) for m in CRASH.finditer(log)][:4], "err_lines": [l[:200] for l in log.splitlines() if SB.ERRLINE.search(l)][:6],
                       "cancelled_lines": len(CANCELLED.findall(log)), "abandoned": rec.get("abandoned", 0),
                       "request_lines": len(SB.engine_lines(log)), "split_reads": sum(1 for l in SB.engine_lines(log) if l["checkpoints"] >= 1)}
    rec["cancel_verdict"], rec["cancel_bad"] = grade(rec)
    (out / "probe.json").write_text(json.dumps(rec, indent=1, sort_keys=True, default=str))
    print(f"{a.label}: cancel {rec['cancel_verdict']} {rec['cancel_bad']} evidence {rec['evidence']}")
    return 0
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--engine", required=True)
    r.add_argument("--pack", required=True)
    r.add_argument("--serve-py", required=True)
    r.add_argument("--prof")
    r.add_argument("--out", required=True)
    r.add_argument("--port", type=int, default=18095)
    r.add_argument("--server-args", default="")
    r.add_argument("--env", action="append")
    r.add_argument("--label", required=True)
    r.add_argument("--k", type=int, default=6)
    r.add_argument("--lp-tokens", type=int, default=40)
    r.add_argument("--rounds", type=int, default=12)
    r.add_argument("--victims", type=int, default=6)
    r.add_argument("--survivors", type=int, default=3)
    r.add_argument("--cancel-tokens", type=int, default=64)
    c = sub.add_parser("compare")
    c.add_argument("ctl")
    c.add_argument("new")
    c.add_argument("--out", required=True)
    g = sub.add_parser("grade")
    g.add_argument("probe")
    a = ap.parse_args(argv)
    if a.cmd == "run":
        return run(a)
    if a.cmd == "grade":
        v, bad = grade(json.load(open(a.probe)))
        print(v, bad)
        return 0 if v == "pass" else 1
    res = compare(json.load(open(a.ctl)), json.load(open(a.new)))
    Path(a.out).write_text(json.dumps(res, indent=1, sort_keys=True))
    from collections import Counter
    print("logprob parity:", dict(Counter(r["verdict"] for r in res["rows"])), res["verdict"], res["bad"][:3])
    return 0 if res["verdict"] == "pass" else 1
if __name__ == "__main__":
    sys.exit(main())
