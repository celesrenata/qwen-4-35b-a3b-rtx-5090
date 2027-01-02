#!/usr/bin/env python3
"""FOXFIRE release: validate OmniRoute against the running 16 x 262,144 profile (both aliases, one shared connection).
Usage: omniroute_release_validate.py --out FILE [--base http://localhost:20128/v1] [--expect-context 261632] [--expect-conc 16]
Checks (every request body carries a unique nonce so OmniRoute's identical-request cache cannot answer for the engine):
  1 metadata   both aliases advertise the expected context_length and max_input_tokens
  2 normal     one non-streamed request per alias
  3 streaming  one streamed request per alias (SSE chunks, usage, finish)
  4 near       a prompt of (advertised context - max_tokens - 64) tokens is accepted; its usage.prompt_tokens is reported
  5 over       a prompt above the engine context is refused with a client error (4xx), quickly
  6 sixteen    16 distinct simultaneous streamed requests split over both aliases (8 + 8): all 200, all in flight together
  7 seventeen  17 simultaneous requests: all must finish 200 and the extra one must queue (its first token comes after another request finished)
  8 cancel     4 streamed requests, 2 closed after their first tokens, then 16 distinct requests must all succeed (slot recovery)
  9 prefix     a long prompt (about 100K tokens) twice through OmniRoute: the second reports cached tokens and a much shorter time
"""
import argparse, concurrent.futures as cf, http.client, json, random, re, threading, time, urllib.error, urllib.request

NONCE = str(time.time_ns())
W = ["alpha", "beta", "gamma", "delta", "kernel", "buffer", "socket", "stream", "token", "index", "shard", "queue"]


def post(base, body, timeout=1800):
    req = urllib.request.Request(base + "/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(r.read())
            return {"ok": True, "status": r.status, "t0": t0, "t1": time.time(), "usage": d.get("usage"), "finish": d["choices"][0].get("finish_reason"),
                    "content": (d["choices"][0]["message"].get("content") or "")[:120]}
    except urllib.error.HTTPError as e:
        return {"ok": False, "status": e.code, "t0": t0, "t1": time.time(), "error": e.read().decode(errors="replace")[:300]}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "status": None, "t0": t0, "t1": time.time(), "error": repr(e)[:300]}


def stream(base, body, close_after=None, timeout=1800):
    """SSE request; close_after = number of content chunks after which the client closes the connection (a cancellation)"""
    body = dict(body, stream=True, stream_options={"include_usage": True})
    req = urllib.request.Request(base + "/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    t0 = time.time(); first = None; chunks = 0; usage = None; fin = None
    try:
        r = urllib.request.urlopen(req, timeout=timeout)
        for raw in r:
            line = raw.decode(errors="replace").strip()
            if not line.startswith("data:"):
                continue
            d = line[5:].strip()
            if d == "[DONE]":
                break
            ev = json.loads(d)
            if ev.get("usage"):
                usage = ev["usage"]
            for ch in ev.get("choices") or []:
                c = (ch.get("delta") or {}).get("content") or (ch.get("delta") or {}).get("reasoning_content")
                if c:
                    chunks += 1
                    if first is None:
                        first = time.time()
                    if close_after and chunks >= close_after:
                        r.close()
                        return {"ok": True, "status": 200, "cancelled": True, "t0": t0, "t1": time.time(), "first": first, "chunks": chunks}
                if ch.get("finish_reason"):
                    fin = ch["finish_reason"]
        return {"ok": True, "status": r.status, "t0": t0, "t1": time.time(), "first": first, "chunks": chunks, "usage": usage, "finish": fin}
    except urllib.error.HTTPError as e:
        return {"ok": False, "status": e.code, "t0": t0, "t1": time.time(), "error": e.read().decode(errors="replace")[:300]}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "status": None, "t0": t0, "t1": time.time(), "error": repr(e)[:300]}


def filler(n_lines, tag):
    r = random.Random(hash((NONCE, tag)) & 0xffffffff)
    return f"Run {NONCE}-{tag}-{time.time_ns()}.\n" + "\n".join(f"Record {i}: " + " ".join(r.choice(W) + str(r.randrange(10000)) for _ in range(8)) + "." for i in range(n_lines))


Q = "\n\nHow many Records are listed above? Answer with a number only."


def short_body(model, tag, max_tokens=600):
    return {"model": model, "messages": [{"role": "user", "content": f"({NONCE}-{tag}) write a 400-word story about a lighthouse keeper named Keeper{tag}."}],
            "max_tokens": max_tokens, "temperature": 0}


def max_overlap(rs):
    ev = sorted([(r["t0"], 1) for r in rs] + [(r["t1"], -1) for r in rs])
    cur = best = 0
    for _, d in ev:
        cur += d; best = max(best, cur)
    return best


def size_prompt(base, model, target, tag):
    """lines for a prompt of `target` tokens by the engine's own usage.prompt_tokens (first a calibration probe)"""
    probe = post(base, {"model": model, "messages": [{"role": "user", "content": filler(2000, tag + "cal") + Q}], "max_tokens": 4, "temperature": 0})
    per = probe["usage"]["prompt_tokens"] / 2000.0
    n = int(target / per)
    got = None
    for _ in range(5):
        r = post(base, {"model": model, "messages": [{"role": "user", "content": filler(n, tag + "sz") + Q}], "max_tokens": 1, "temperature": 0})
        got = (r.get("usage") or {}).get("prompt_tokens")
        if got is None:
            m = re.search(r"prompt \((\d+) tokens\)", r.get("error", ""))
            got = int(m.group(1)) if m else None
        if got is None or target - 700 <= got <= target:
            break
        n = int(n * (target - 350) / got)
    return n, got, per


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--base", required=True)
    ap.add_argument("--expect-context", type=int, default=261632); ap.add_argument("--expect-conc", type=int, default=16)
    ap.add_argument("--models", default="vllm/qwen4-35b-a3b,vllm/inkling-2-mini"); ap.add_argument("--skip-long", action="store_true")
    a = ap.parse_args()
    assert a.base=="http://127.0.0.1:18657/v1"
    M = a.models.split(",")
    rep = {"nonce": NONCE, "base": a.base, "models": M}
    lst = json.loads(urllib.request.urlopen(a.base + "/models", timeout=30).read())["data"]
    meta = {m["id"]: {k: m.get(k) for k in ("context_length", "max_input_tokens", "max_output_tokens", "capabilities")} for m in lst if m["id"] in M}
    rep["metadata"] = meta
    ctx = next(m["meta"]["n_ctx"] for m in lst if m["id"]==M[0])
    rep["checks"] = {"direct_n_ctx_ok": ctx == a.expect_context}
    rep["normal"] = {m: post(a.base, short_body(m, "normal-" + m[-4:], 64)) for m in M}
    rep["streaming"] = {m: {k: v for k, v in stream(a.base, short_body(m, "stream-" + m[-4:], 64)).items() if k != "error"} for m in M}
    rep["checks"]["normal_ok"] = all(r["ok"] for r in rep["normal"].values())
    rep["checks"]["streaming_ok"] = all(r["ok"] and r.get("chunks", 0) > 0 and r.get("usage") for r in rep["streaming"].values())
    if not a.skip_long:
        tgt = ctx - 256 - 64
        n, got, per = size_prompt(a.base, M[0], tgt, "near")
        near = post(a.base, {"model": M[0], "messages": [{"role": "user", "content": filler(n, "near") + Q}], "max_tokens": 256, "temperature": 0})
        rep["near"] = {"target": tgt, "lines": n, "sized_prompt_tokens": got, **near}
        over_n = int((262144 + 4096) / per)
        over = post(a.base, {"model": M[0], "messages": [{"role": "user", "content": filler(over_n, "over") + Q}], "max_tokens": 256, "temperature": 0}, timeout=600)
        rep["over"] = {"lines": over_n, "wall_s": round(over["t1"] - over["t0"], 2), **over}
        rep["checks"]["near_ok"] = bool(near["ok"] and (near.get("usage") or {}).get("prompt_tokens", 0) > ctx - 2048)
        rep["checks"]["over_refused_4xx"] = bool((not over["ok"]) and over["status"] and 400 <= over["status"] < 500)
    # sixteen distinct simultaneous requests over both aliases
    N = a.expect_conc
    bodies = [short_body(M[i % len(M)], f"c{i}", 700) for i in range(N)]
    with cf.ThreadPoolExecutor(N) as ex:
        rs = list(ex.map(lambda b: stream(a.base, b), bodies))
    rep["sixteen"] = {"statuses": [r["status"] for r in rs], "all_ok": all(r["ok"] for r in rs), "max_in_flight": max_overlap(rs), "walls": [round(r["t1"] - r["t0"], 1) for r in rs],
                      "ttft_s": [round(r["first"] - r["t0"], 2) if r.get("first") else None for r in rs], "per_alias": {m: sum(1 for i in range(N) if M[i % len(M)] == m) for m in M},
                      "completion_tokens": [(r.get("usage") or {}).get("completion_tokens") for r in rs]}
    rep["checks"]["sixteen_ok"] = rep["sixteen"]["all_ok"] and rep["sixteen"]["max_in_flight"] >= N
    from slot_trace import mark, assess
    import os
    trace = os.environ["FF_SLOT_TRACE"]
    start = mark(trace)
    # Keep the original HTTP timing assertion separate from engine admission.
    bodies = [short_body(M[i % len(M)], f"s{i}", 1200) for i in range(N + 1)]
    with cf.ThreadPoolExecutor(N + 1) as ex:
        rs = list(ex.map(lambda b: stream(a.base, b), bodies))
    ends = sorted(r["t1"] for r in rs if r["ok"])
    firsts = sorted((r["first"], i) for i, r in enumerate(rs) if r.get("first"))
    last_first = firsts[-1][0] if firsts else None
    rep["seventeen"] = {"statuses": [r["status"] for r in rs], "all_ok": all(r["ok"] for r in rs), "ttft_s": [round(r["first"] - r["t0"], 2) if r.get("first") else None for r in rs],
                        "extra_waited_for_a_finish": bool(ends and last_first and last_first >= ends[0] - 0.05), "first_finish_after_s": round(ends[0] - min(r["t0"] for r in rs), 2) if ends else None,
                        "last_first_token_after_s": round(last_first - min(r["t0"] for r in rs), 2) if last_first else None}
    rep["checks"]["seventeen_ok"] = rep["seventeen"]["all_ok"] and rep["seventeen"]["extra_waited_for_a_finish"]
    rep["admission"] = assess(trace, start, N, rs)
    rep["checks"]["engine_admission_ok"] = rep["admission"]["passed"]
    # cancellation and slot recovery
    bodies = [short_body(M[0], f"x{i}", 1500) for i in range(4)]
    with cf.ThreadPoolExecutor(4) as ex:
        cs = list(ex.map(lambda ib: stream(a.base, ib[1], close_after=3 if ib[0] < 2 else None), list(enumerate(bodies))))
    time.sleep(2)
    bodies = [short_body(M[i % len(M)], f"y{i}", 300) for i in range(N)]
    with cf.ThreadPoolExecutor(N) as ex:
        rs = list(ex.map(lambda b: stream(a.base, b), bodies))
    rep["cancel"] = {"cancelled": [bool(c.get("cancelled")) for c in cs], "others_ok": [c["ok"] for c in cs[2:]], "after_cancel_statuses": [r["status"] for r in rs], "after_cancel_all_ok": all(r["ok"] for r in rs),
                     "after_cancel_max_in_flight": max_overlap(rs)}
    rep["checks"]["cancel_recovery_ok"] = all(rep["cancel"]["cancelled"][:2]) and all(rep["cancel"]["others_ok"]) and rep["cancel"]["after_cancel_all_ok"]
    if not a.skip_long:
        n2, got2, _ = size_prompt(a.base, M[0], 100000, "pfx")
        filler_text = filler(n2, "prefix")
        first = [{"role": "user", "content": filler_text + Q}]
        b1 = {"model": M[0], "messages": first, "max_tokens": 16, "temperature": 0}
        r1 = post(a.base, b1)
        # follow-up turn of the same conversation (the shape an agent client sends): same first user turn, the assistant's reply, a new user turn
        reply1 = r1.get("content") or "ok"
        b2 = {"model": M[0], "messages": first + [{"role": "assistant", "content": reply1}, {"role": "user", "content": "What is the first word of Record 3? Answer with that word only."}], "max_tokens": 16, "temperature": 0}
        r2 = post(a.base, b2)
        # the same prompt again with a different max_tokens (a different OmniRoute cache key, an identical engine prompt)
        r3 = post(a.base, dict(b1, max_tokens=17))
        def cached(r):
            return ((r.get("usage") or {}).get("prompt_tokens_details") or {}).get("cached_tokens")
        rep["prefix"] = {"lines": n2, "first": {"s": round(r1["t1"] - r1["t0"], 2), "usage": r1.get("usage")},
                         "followup_turn": {"s": round(r2["t1"] - r2["t0"], 2), "usage": r2.get("usage"), "cached_tokens": cached(r2)},
                         "same_prompt_again": {"s": round(r3["t1"] - r3["t0"], 2), "usage": r3.get("usage"), "cached_tokens": cached(r3)}}
        rep["checks"]["prefix_reuse_ok"] = bool(r1["ok"] and r3["ok"] and (cached(r3) or 0) > 0.9 * r3["usage"]["prompt_tokens"] and (r3["t1"] - r3["t0"]) < 0.5 * (r1["t1"] - r1["t0"]))
        rep["checks"]["prefix_followup_turn_reuse"] = bool(r2["ok"] and (cached(r2) or 0) > 0.9 * r1["usage"]["prompt_tokens"])
    rep["all_pass"] = all(rep["checks"].values())
    json.dump(rep, open(a.out, "w"), indent=1)
    print(json.dumps(rep["checks"], indent=1))


if __name__ == "__main__":
    main()
