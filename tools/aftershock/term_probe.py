#!/usr/bin/env python3
"""AFTERSHOCK AS-02 termination checks, inside a gpuq job. Greedy native (--spec 0), --max-running 2, --max-context 4096, --prompt-cache 4.
Two servers run the SAME request sequence: the test engine with BASALT_QWEN4_LAUNCH_AHEAD=1 (ON) and a control (--control-engine, variable unset).
Every case is followed by a fixed follow-up request F on the same server. Checks, all from replies and engine lines:
  case equality    the case's reply on ON equals the control's reply (sha256 of text + tool calls + finish_reason + completion_tokens)
  follow-up        F after the case on ON equals F on the control's cold start (before any case), so an extra iteration cannot have changed state
  active           the ON engine log shows launch-ahead windows released and run (> 0)  [the grader fails if the feature never ran]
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
F = U1(text(40, "follow") + "\nWhat does line 5 say? One short sentence.")
def cancel_stream():
    sk = socket.create_connection(("127.0.0.1", a.port)); body = json.dumps({"messages": U1("Write a 1500-word essay about rivers."), "temperature": 0, "max_tokens": 2000, "reasoning_effort": "none", "stream": True}).encode()
    sk.sendall(b"POST /v1/chat/completions HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\nContent-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body)
    got = b""; t0 = time.time()
    while got.count(b"data:") < 10 and time.time() - t0 < 120:
        ch = sk.recv(4096)
        if not ch: break
        got += ch
    sk.close(); time.sleep(1.5); return {"http": 200, "sha": "cancel-events-%d" % min(got.count(b"data:"), 10), "events": got.count(b"data:"), "text": "", "finish": None, "tokens": None, "cached": 0, "calls": []}
def run_cases():
    r = {}
    r["F0"] = post(F)
    steps = []
    steps.append(("eos", lambda: post(U1("Reply with the single word OK."), max_tokens=64)))
    steps.append(("stop_string", lambda: post(U1("Count from 1 to 40, numbers separated by single spaces, nothing else."), max_tokens=200, stop=["17"])))
    steps.append(("max_tokens", lambda: post(U1("Write a long story about a lighthouse keeper."), max_tokens=37)))
    steps.append(("context", lambda: post(U1(text(110, "ctx") + "\nNow count upwards from 1, numbers separated by single spaces, and never stop."), max_tokens=CTX)))
    steps.append(("cancel", cancel_stream))
    steps.append(("tool_call", lambda: post(U1("Call unit_status for unit 3 and unit 5, one call each, in a single reply."), max_tokens=200, tools=TOOLS)))
    def reuse():
        outs = [post(U1(text(30 + 3 * i, f"reuse{i}") + "\nWhat does line 2 say? One sentence."), max_tokens=48) for i in range(5)]
        return {"http": 200, "sha": hashlib.sha256("".join(o["sha"] for o in outs).encode()).hexdigest(), "text": "", "finish": None, "tokens": None, "cached": 0, "calls": []}
    steps.append(("slot_reuse", reuse))
    def prefix():
        t1 = U1(text(120, "prefix") + "\nWhat does line 3 say? One short sentence.")
        o1 = post(t1, max_tokens=60)
        o2 = post(t1 + [{"role": "assistant", "content": o1["text"]}, {"role": "user", "content": "Now what does line 9 say?"}], max_tokens=60)
        return {"http": 200, "sha": hashlib.sha256((o1["sha"] + o2["sha"]).encode()).hexdigest(), "text": o2["text"], "finish": o2["finish"], "tokens": o2["tokens"], "cached": o2["cached"], "calls": []}
    steps.append(("prefix_cache", prefix))
    for nm, fn in steps:
        r[nm] = fn(); r["F_after_" + nm] = post(F)
    return r
def serve(tag, engine, la):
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
        res = run_cases()
    finally:
        for s in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
            try: os.killpg(p.pid, s)
            except ProcessLookupError: break
            try: p.wait(timeout=60); break
            except subprocess.TimeoutExpired: continue
        f.close()
    log = (d / "server.out").read_text(errors="replace") + "".join(x.read_text(errors="replace") for x in (d / "home").rglob("engine.log"))
    return res, log
on, on_log = serve("on", a.engine, True)
off, off_log = serve("control", a.control_engine, False)
checks = {}
names = ["eos", "stop_string", "max_tokens", "context", "cancel", "tool_call", "slot_reuse", "prefix_cache"]
for n in names:
    c = {"case_equal": on[n]["sha"] == off[n]["sha"], "followup_equals_cold": on["F_after_" + n]["sha"] == off["F0"]["sha"], "control_followup_equals_cold": off["F_after_" + n]["sha"] == off["F0"]["sha"],
         "on": {k: on[n].get(k) for k in ("http", "finish", "prompt", "tokens", "cached", "events")}, "control": {k: off[n].get(k) for k in ("http", "finish", "prompt", "tokens", "cached", "events")}}
    c["ok"] = c["case_equal"] and c["followup_equals_cold"]
    checks[n] = c
checks["eos"]["ok"] &= on["eos"]["finish"] == "stop" and (on["eos"]["tokens"] or 0) < 60
checks["stop_string"]["ok"] &= "17" not in on["stop_string"]["text"] and on["stop_string"]["finish"] == "stop"
checks["max_tokens"]["ok"] &= on["max_tokens"]["tokens"] == 37 and on["max_tokens"]["finish"] == "length"
checks["context"]["ok"] &= on["context"]["http"] == 200 and on["context"]["finish"] == "length" and (on["context"]["prompt"] or 0) + (on["context"]["tokens"] or 0) >= CTX - 8
checks["cancel"]["ok"] &= on["cancel"]["events"] >= 10
checks["tool_call"]["ok"] &= len(on["tool_call"]["calls"]) >= 1
checks["prefix_cache"]["ok"] &= on["prefix_cache"]["cached"] > 0
released = [int(m.group(2)) for m in re.finditer(r"(\d+) gated windows enqueued, (\d+) released and run", on_log)] + [int(m.group(2)) for m in re.finditer(r"launch-ahead: (\d+) enqueued, (\d+) released", on_log)]
captured = "launch-ahead: captured the gated one-row window" in on_log
off_la = [l for l in off_log.splitlines() if "launch-ahead" in l]
checks["active"] = {"ok": captured and bool(released) and max(released) > 0, "captured_line": captured, "max_released_reported": max(released) if released else None, "control_launch_ahead_lines": len(off_la),
                    "lines": [l[:240] for l in on_log.splitlines() if "launch-ahead" in l][:8]}
checks["control_clean"] = {"ok": not off_la}
res = {"engine": a.engine, "control": a.control_engine, "checks": checks, "all_ok": all(v["ok"] for v in checks.values())}
(OUT / "term.json").write_text(json.dumps(res, indent=1)); print(json.dumps({k: v["ok"] for k, v in checks.items()}))
sys.exit(0 if res["all_ok"] else 1)
