#!/usr/bin/env python3
"""Start the Basalt server as a child, run a fixed set of requests against it, shut it down, print FOXFIRE_MEASURE lines.

    serve_probe.py --label NAME --prompts PROMPTS.json --port P --checks tokenize,completion,json,tool [--max-tokens N]
                   [--ready-timeout S] [--grace S] -- SERVER_COMMAND ...

The server is the only thing started. Requests go to 127.0.0.1 only. Steps emitted (each one FOXFIRE_MEASURE line with `step`):
  <label>_load       time to /health ok, /props excerpt
  tokenize           server /tokenize ids vs the authoritative encoder ids of the prompt text
  completion         greedy /v1/completions on the authoritative token ids (twice: hashes must agree)
  structured_json    chat completion with response_format json_object (text kept for the validator)
  tool_call          chat completion with the get_weather tool (text kept for the validator)
  shutdown           SIGINT to the server, exit latency, return code
"""
from __future__ import annotations

import argparse
import hashlib
import json
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request

MEASURE = "FOXFIRE_MEASURE "


def http(method, url, body=None, timeout=600):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, json.loads(r.read() or b"null")


def emit(step, **kw):
    print(MEASURE + json.dumps({"step": step, **kw}, sort_keys=True), flush=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--prompts", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--checks", default="tokenize,completion,json,tool")
    ap.add_argument("--max-tokens", type=int, default=48)
    ap.add_argument("--ready-timeout", type=float, default=900)
    ap.add_argument("--grace", type=float, default=60)
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    a = ap.parse_args(argv)
    cmd = a.cmd[1:] if a.cmd and a.cmd[0] == "--" else a.cmd
    prompts = json.load(open(a.prompts))
    base = f"http://127.0.0.1:{a.port}"
    checks = set(a.checks.split(","))
    t0 = time.time()
    server = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    rc = 1
    try:
        ready = None
        while time.time() - t0 < a.ready_timeout:
            if server.poll() is not None:
                emit(f"{a.label}_load", ok=False, reason=f"server exited {server.returncode}")
                return 1
            try:
                if http("GET", base + "/health", timeout=5)[0] == 200:
                    ready = time.time() - t0
                    break
            except (urllib.error.URLError, OSError, ValueError):
                time.sleep(2)
        if ready is None:
            emit(f"{a.label}_load", ok=False, reason="not healthy before timeout")
            return 1
        try:
            props = http("GET", base + "/props")[1]
        except Exception:  # noqa: BLE001
            props = None
        emit(f"{a.label}_load", ok=True, seconds_to_healthy=round(ready, 1), props_keys=sorted(props)[:40] if isinstance(props, dict) else None)
        if "tokenize" in checks:
            res = {}
            for name, p in prompts["prompts"].items():
                _, r = http("POST", base + "/tokenize", {"content": p["text"], "parse_special": True})
                got = r.get("tokens") if isinstance(r, dict) else r
                res[name] = {"equal": got == p["token_ids"], "server_n": len(got or []), "encoder_n": p["n_tokens"]}
            emit("tokenize", per_prompt=res, all_equal=all(v["equal"] for v in res.values()))
        if "completion" in checks:
            ids = prompts["prompts"]["greedy_short"]["token_ids"]
            outs = []
            for _ in range(2):
                _, r = http("POST", base + "/v1/completions", {"prompt": ids, "max_tokens": a.max_tokens, "temperature": 0, "seed": 1})
                outs.append(r["choices"][0]["text"])
            emit("completion", texts_equal=outs[0] == outs[1], sha256=hashlib.sha256(outs[0].encode()).hexdigest(), text=outs[0][:400], mode=a.label)
        if "json" in checks:
            _, r = http("POST", base + "/v1/chat/completions", {"messages": prompts["prompts"]["json_structured"]["messages"], "max_tokens": 128,
                                                              "temperature": 0, "response_format": {"type": "json_object"}})
            emit("structured_json", answer_text=r["choices"][0]["message"].get("content"))
        if "tool" in checks:
            _, r = http("POST", base + "/v1/chat/completions", {"messages": prompts["prompts"]["tool_call"]["messages"], "tools": prompts["prompts"]["tool_call"]["tools"],
                                                              "max_tokens": 256, "temperature": 0})
            msg = r["choices"][0]["message"]
            calls = msg.get("tool_calls") or []
            text = msg.get("content") or ""
            if calls:   # server-parsed: re-emit in the checkpoint grammar so the validator parses one format
                c = calls[0]["function"]
                args = json.loads(c["arguments"]) if isinstance(c["arguments"], str) else c["arguments"]
                text = f"<tool_call>\n<function={c['name']}>\n" + "".join(f"<parameter={k}>\n{v}\n</parameter>\n" for k, v in args.items()) + "</function>\n</tool_call>"
            emit("tool_call", answer_text=text, server_parsed=bool(calls))
    finally:
        s0 = time.time()
        server.send_signal(signal.SIGINT)
        try:
            rc = server.wait(timeout=a.grace)
            killed = False
        except subprocess.TimeoutExpired:
            server.kill()
            rc = server.wait()
            killed = True
        emit("shutdown", signalled=True, killed_after_grace=killed, returncode=rc, exit_latency_s=round(time.time() - s0, 2), label=a.label)
    return 0


if __name__ == "__main__":
    sys.exit(main())
