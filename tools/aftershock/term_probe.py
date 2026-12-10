#!/usr/bin/env python3
"""AFTERSHOCK AS-02 termination checks, inside a gpuq job. Greedy native (--spec 0), --max-running 2, --max-context 4096, --prompt-cache 4.
Every case runs on its own fresh server for three engines: ON (the test engine with BASALT_QWEN4_LAUNCH_AHEAD=1), OFF (the test engine, variable unset) and CTL (--control-engine, c072w).
After the case a follow-up request F_<case> is sent on the same server. Each F_<case> is a different prompt (distinct from the first token on) that no server has seen, so it cannot
be served from a prefix snapshot of an earlier request; its cached_tokens are recorded. A separate REF server (c072w) answers every F_<case> cold, before any case. Checks, from replies and engine lines:
  case equality    the case's reply on ON and on OFF equals CTL's (sha256 of text + tool calls + finish_reason + completion_tokens; cancel: the text of the first 10 stream events)
  follow-up        F_<case> after the case on ON (and on OFF, CTL) equals REF's cold answer, so an extra iteration cannot have changed state
  active           the ON engine's exit report shows launch-ahead windows released and run for THIS case (> 0 where the case decodes more than 8 tokens); reported per case, with gate/skip/timeout/rerun counts
  control_clean    the OFF engine log (the as02 build with the variable unset) has no launch-ahead line other than zero counts, and CTL has none
Cases: eos (short answer ends on EOS), stop_string, max_tokens, context (--fit-max-tokens; generation runs until prompt + output fill the context), cancel (stream closed after 10 events),
tool_call (tool-call end), slot_reuse (five distinct requests in turn on two slots), prefix_cache (turn 2 with the turn-1 history: cached tokens > 0).
Writes OUT/term.json; exit 0 only when every check is ok."""
import argparse, hashlib, json, os, pathlib, re, shlex, signal, socket, subprocess, sys, time, urllib.error, urllib.request
ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--control-engine", required=True); ap.add_argument("--serve-py", required=True)
ap.add_argument("--pack", required=True); ap.add_argument("--out", required=True); ap.add_argument("--port", type=int, default=18511); ap.add_argument("--extra", default="")
a = ap.parse_args(); OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
U = f"http://127.0.0.1:{a.port}"
CTX = 4096
def text(n, tag): return f"[{tag}] Report.\n" + "\n".join(f"Line {i}: unit {(i * 7 + len(tag)) % 17} lists {i * 7 % 101} items." for i in range(n))
TOOLS = [{"type": "function", "function": {"name": "unit_status", "description": "Status of one report unit", "parameters": {"type": "object", "properties": {"unit": {"type": "integer"}}, "required": ["unit"]}}}]
def post(messages, max_tokens=96, stop=None, tools=None, timeout=900):
    body = {"messages": messages, "temperature": 0, "max_tokens": max_tokens, "reasoning_effort": "none", "stream": False}
    if stop: body["stop"] = stop
    if tools: body["tools"] = tools
    r = urllib.request.Request(U + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    try: d = json.load(urllib.request.urlopen(r, timeout=timeout))
    except urllib.error.HTTPError as e: return {"http": e.code, "sha": hashlib.sha256(e.read()).hexdigest(), "text": "", "finish": None, "tokens": None, "cached": 0, "calls": []}
    ch = d["choices"][0]; m = ch["message"]; c = m.get("content") or ""
    calls = [{"name": (t.get("function") or {}).get("name"), "arguments": (t.get("function") or {}).get("arguments")} for t in (m.get("tool_calls") or [])]
    u = d.get("usage", {})
    key = json.dumps([c, calls, ch.get("finish_reason"), u.get("completion_tokens")])
    return {"http": 200, "sha": hashlib.sha256(key.encode()).hexdigest(), "text": c, "finish": ch.get("finish_reason"), "tokens": u.get("completion_tokens"),
            "prompt": u.get("prompt_tokens"), "cached": (u.get("prompt_tokens_details") or {}).get("cached_tokens", 0) or 0, "calls": calls}
def U1(t): return [{"role": "user", "content": t}]
def F(i): return U1(text(40, "fup%d" % i) + "\nWhat does line 5 say? One short sentence.")
def cancel_stream():
    sk = socket.create_connection(("127.0.0.1", a.port)); body = json.dumps({"messages": U1("Write a 1500-word essay about rivers."), "temperature": 0, "max_tokens": 2000, "reasoning_effort": "none", "stream": True}).encode()
    sk.sendall(b"POST /v1/chat/completions HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\nContent-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body)
    got = b""; t0 = time.time()
    while got.count(b"data:") < 10 and time.time() - t0 < 120:
        ch = sk.recv(4096)
        if not ch: break
        got += ch
    sk.close(); time.sleep(1.5)
    deltas = []
    for ln in got.decode(errors="replace").splitlines():
        if ln.startswith("data:") and "[DONE]" not in ln:
            try: deltas.append("".join((c.get("delta") or {}).get("content") or "" for c in json.loads(ln[5:]).get("choices", [])))
            except Exception: pass
    deltas = deltas[:10]
    return {"http": 200, "sha": hashlib.sha256(json.dumps(deltas).encode()).hexdigest(), "events": got.count(b"data:"), "text": "".join(deltas), "finish": None, "tokens": None, "cached": 0, "calls": []}
def mk_cases():
    c = {}
    c["eos"] = lambda: post(U1("Reply with the single word OK."), max_tokens=64)
    c["stop_string"] = lambda: post(U1("Count from 1 to 40, numbers separated by single spaces, nothing else."), max_tokens=200, stop=["17"])
    c["max_tokens"] = lambda: post(U1("Write a long story about a lighthouse keeper."), max_tokens=37)
    c["context"] = lambda: post(U1(text(110, "ctx") + "\nNow count upwards from 1, numbers separated by single spaces, and never stop."), max_tokens=CTX)
    c["cancel"] = cancel_stream
    c["tool_call"] = lambda: post(U1("Call unit_status for unit 3 and unit 5, one call each, in a single reply."), max_tokens=200, tools=TOOLS)
    def reuse():
        outs = [post(U1(text(30 + 3 * i, f"reuse{i}") + "\nWhat does line 2 say? One sentence."), max_tokens=48) for i in range(5)]
        return {"http": 200, "sha": hashlib.sha256("".join(o["sha"] for o in outs).encode()).hexdigest(), "text": "", "finish": None, "tokens": sum(o["tokens"] or 0 for o in outs), "cached": 0, "calls": []}
    c["slot_reuse"] = reuse
    def prefix():
        t1 = U1(text(120, "prefix") + "\nWhat does line 3 say? One short sentence.")
        o1 = post(t1, max_tokens=60)
        o2 = post(t1 + [{"role": "assistant", "content": o1["text"]}, {"role": "user", "content": "Now what does line 9 say?"}], max_tokens=60)
        return {"http": 200, "sha": hashlib.sha256((o1["sha"] + o2["sha"]).encode()).hexdigest(), "text": o2["text"], "finish": o2["finish"], "tokens": o2["tokens"], "cached": o2["cached"], "calls": []}
    c["prefix_cache"] = prefix
    return c
NAMES = ["eos", "stop_string", "max_tokens", "context", "cancel", "tool_call", "slot_reuse", "prefix_cache"]
def serve(tag, engine, la, work):
    d = OUT / tag; d.mkdir(exist_ok=True); (d / "home").mkdir(exist_ok=True)
    cmd = [engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", str(CTX), "--max-running", "2", "--spec", "0",
           "--kv", "nvfp4", "--greedy", "--gpu", "0", "--eos-ids", "248046,248044", "--vram-reserve-mib", "1024", "--prompt-cache", "4", "--fit-max-tokens"] + shlex.split(a.extra)
    env = dict(os.environ, HOME=str(d / "home")); env.pop("BASALT_QWEN4_LAUNCH_AHEAD", None)
    if la: env["BASALT_QWEN4_LAUNCH_AHEAD"] = "1"
    f = open(d / "server.out", "w"); p = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, env=env, start_new_session=True)
    try:
        t0 = time.monotonic(); ok = False
        while time.monotonic() - t0 < 900:
            if p.poll() is not None: break
            try:
                if json.load(urllib.request.urlopen(U + "/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": ok = True; break
            except Exception: pass
            time.sleep(0.5)
        if not ok: raise SystemExit(f"{tag}: not loaded")
        res = work()
    finally:
        for s in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
            try: os.killpg(p.pid, s)
            except ProcessLookupError: break
            try: p.wait(timeout=60); break
            except subprocess.TimeoutExpired: continue
        f.close()
    log = (d / "server.out").read_text(errors="replace") + "".join(x.read_text(errors="replace") for x in (d / "home").rglob("engine.log"))
    return res, log
def la_report(log):
    m = re.findall(r"launch-ahead: on, (\d+) gated windows enqueued, (\d+) released and run, (\d+) skipped by the host, (\d+) by the device's stop state, (\d+) gate timeouts, (\d+) rerun", log)
    if not m: return None
    e, r, sk, dv, to, rr = map(int, m[-1])
    return {"enqueued": e, "released": r, "skipped_host": sk, "device_stops": dv, "timeouts": to, "rerun": rr, "gated_and_run": r - rr}
# REF: c072w answers every follow-up cold
ref, _ = serve("ref", a.control_engine, False, lambda: {n: post(F(i)) for i, n in enumerate(NAMES)})
runs = {}
for arm, eng, la in (("on", a.engine, True), ("off", a.engine, False), ("ctl", a.control_engine, False)):
    for i, n in enumerate(NAMES):
        def work(n=n, i=i):
            c = mk_cases()[n](); return {"case": c, "fup": post(F(i))}
        res, log = serve(f"{arm}_{n}", eng, la, work)
        runs[(arm, n)] = (res, log)
checks = {}
for i, n in enumerate(NAMES):
    on, on_log = runs[("on", n)]; off, off_log = runs[("off", n)]; ctl, ctl_log = runs[("ctl", n)]
    rep = la_report(on_log); lines_off = [l for l in off_log.splitlines() if "launch-ahead" in l and "launch-ahead: off" not in l]; lines_ctl = [l for l in ctl_log.splitlines() if "launch-ahead" in l]
    row = lambda r: {k: r["case"].get(k) for k in ("http", "finish", "prompt", "tokens", "cached", "events")}
    c = {"case_equal_on_ctl": on["case"]["sha"] == ctl["case"]["sha"], "case_equal_off_ctl": off["case"]["sha"] == ctl["case"]["sha"],
         "followup_on_equals_cold": on["fup"]["sha"] == ref[n]["sha"], "followup_off_equals_cold": off["fup"]["sha"] == ref[n]["sha"], "followup_ctl_equals_cold": ctl["fup"]["sha"] == ref[n]["sha"],
         "followup_cached_tokens": {"on": on["fup"]["cached"], "off": off["fup"]["cached"], "ctl": ctl["fup"]["cached"], "ref": ref[n]["cached"]},
         "on": row(on), "control": row(ctl), "la_report_on": rep, "off_launch_ahead_lines": lines_off[:4], "ctl_launch_ahead_lines": len(lines_ctl)}
    c["ok"] = all(c[k] for k in ("case_equal_on_ctl", "case_equal_off_ctl", "followup_on_equals_cold", "followup_off_equals_cold", "followup_ctl_equals_cold"))
    c["ok"] = c["ok"] and not lines_off and not lines_ctl
    c["ok"] = c["ok"] and rep is not None and rep["device_stops"] == 0 and (rep["gated_and_run"] > 0 or n == "eos")
    c["ok"] = c["ok"] and on["fup"]["cached"] == 0 and ref[n]["cached"] == 0
    checks[n] = c
o = {n: runs[("on", n)][0]["case"] for n in NAMES}
checks["eos"]["ok"] &= o["eos"]["finish"] == "stop" and (o["eos"]["tokens"] or 0) < 60
checks["stop_string"]["ok"] &= "17" not in o["stop_string"]["text"] and o["stop_string"]["finish"] == "stop"
checks["max_tokens"]["ok"] &= o["max_tokens"]["tokens"] == 37 and o["max_tokens"]["finish"] == "length"
checks["context"]["ok"] &= o["context"]["http"] == 200 and o["context"]["finish"] == "length" and (o["context"]["prompt"] or 0) + (o["context"]["tokens"] or 0) >= CTX - 8
checks["cancel"]["ok"] &= o["cancel"]["events"] >= 10 and runs[("on", "cancel")][1].count("end=cancelled") >= 1 and runs[("on", "cancel")][1].count("end=cancelled") == runs[("ctl", "cancel")][1].count("end=cancelled")
checks["tool_call"]["ok"] &= len(o["tool_call"]["calls"]) >= 1
checks["prefix_cache"]["ok"] &= o["prefix_cache"]["cached"] > 0
res = {"engine": a.engine, "control": a.control_engine, "checks": checks, "all_ok": all(v["ok"] for v in checks.values())}
(OUT / "term.json").write_text(json.dumps(res, indent=1)); print(json.dumps({k: v["ok"] for k, v in checks.items()}))
sys.exit(0 if res["all_ok"] else 1)
