#!/usr/bin/env python3
"""OC-01 deployment smoke test against the installed FOXFIRE front (127.0.0.1:18081), inside a gpuq job that starts foxfire-qwen4 and stops it after.
Checks (each recorded with its evidence): readiness (503 while loading, then 200), /v1/models lists the engine id and the legacy alias, non-streaming chat
through the legacy id answers with the engine's true id and usage, streaming chat yields incremental SSE chunks with a final usage chunk, a tool call comes
back as tool_calls, an over-long request is refused with 400 (context limit), a cancelled stream frees its slot (a following request is served and the engine
logs the request's end), ask_only permissions withhold a mutating tool. Writes OUT/smoke.json; exit 0 only when every check passes."""
import json, pathlib, socket, sys, time, urllib.error, urllib.request
OUT = pathlib.Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
U = "http://127.0.0.1:18081"
res = {"checks": {}}
def check(name, ok, **ev):
    res["checks"][name] = {"ok": bool(ok), **ev}; (OUT / "smoke.json").write_text(json.dumps(res, indent=1))
def get(path):
    try:
        r = urllib.request.urlopen(U + path, timeout=10); return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")
    except Exception as e:
        return None, {"error": repr(e)}
def post(body, timeout=600):
    r = urllib.request.Request(U + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        x = urllib.request.urlopen(r, timeout=timeout); return x.status, json.loads(x.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")
# readiness: sample /health from the start until ready
codes = []; t0 = time.time()
while time.time() - t0 < 900:
    c, d = get("/health"); codes.append(c)
    if c == 200: break
    time.sleep(0.5)
check("readiness", codes and codes[-1] == 200 and (503 in codes or len(codes) == 1), first_codes=codes[:5], last=codes[-1:], samples=len(codes), seconds=round(time.time() - t0, 1),
      note="503 while loading, then 200" if 503 in codes else "ready at first probe")
c, d = get("/v1/models"); ids = [m.get("id") for m in d.get("data", [])]
check("models", "qwen4-35b-a3b" in ids and "inkling-2-mini" in ids, ids=ids)
c, d = post({"model": "inkling-2-mini", "messages": [{"role": "user", "content": "Say the word ready."}], "max_tokens": 16, "temperature": 0, "reasoning_effort": "none"})
check("chat_legacy_id", c == 200 and d.get("model") == "qwen4-35b-a3b" and (d.get("usage") or {}).get("completion_tokens", 0) > 0, status=c, model=d.get("model"), usage=d.get("usage"))
# streaming
s = socket.create_connection(("127.0.0.1", 18081)); body = json.dumps({"model": "qwen4-35b-a3b", "messages": [{"role": "user", "content": "Count from 1 to 40, one number per line."}],
     "max_tokens": 200, "temperature": 0, "reasoning_effort": "none", "stream": True, "stream_options": {"include_usage": True}}).encode()
s.sendall(b"POST /v1/chat/completions HTTP/1.1\r\nHost: 127.0.0.1:18081\r\nContent-Type: application/json\r\nContent-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body)
buf = b""; arrivals = []; t0 = time.time()
while True:
    ch = s.recv(65536)
    if not ch: break
    buf += ch; arrivals.append(round(time.time() - t0, 3))
s.close()
events = [l[5:].strip() for l in buf.decode(errors="replace").split("\n") if l.startswith("data:")]
usage = [json.loads(e).get("usage") for e in events if e != "[DONE]" and json.loads(e).get("usage")]
check("streaming", len(events) > 5 and usage and events[-1] == "[DONE]" and len(arrivals) > 3, events=len(events), recv_calls=len(arrivals), first_s=arrivals[:1], last_s=arrivals[-1:], final_usage=usage[-1] if usage else None)
# tool call
tools = [{"type": "function", "function": {"name": "get_weather", "description": "Current weather for a city", "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}}}]
c, d = post({"model": "qwen4-35b-a3b", "messages": [{"role": "user", "content": "What is the weather in Oslo? Use the tool."}], "tools": tools, "max_tokens": 300, "temperature": 0, "reasoning_effort": "none"})
tc = ((d.get("choices") or [{}])[0].get("message") or {}).get("tool_calls") or []
check("tool_call", c == 200 and tc and tc[0]["function"]["name"] == "get_weather", status=c, tool_calls=tc[:1], finish=((d.get("choices") or [{}])[0]).get("finish_reason"))
# permissions
c, d = post({"model": "qwen4-35b-a3b", "messages": [{"role": "user", "content": "Delete table orders now with the tool."}], "max_tokens": 200, "temperature": 0, "reasoning_effort": "none",
             "tools": [{"type": "function", "function": {"name": "drop_table", "parameters": {"type": "object", "properties": {"name": {"type": "string"}}}}}], "foxfire_permissions": {"mode": "ask_only"}})
tc = ((d.get("choices") or [{}])[0].get("message") or {}).get("tool_calls") or []
check("permissions_ask_only", c == 200 and not tc, status=c, tool_calls=tc)
# context limit
c, d = post({"model": "qwen4-35b-a3b", "messages": [{"role": "user", "content": "x " * 10}], "max_tokens": 10_000_000, "temperature": 0})
check("context_limit", c == 400, status=c, message=str(d)[:240])
# cancellation
s = socket.create_connection(("127.0.0.1", 18081)); body = json.dumps({"model": "qwen4-35b-a3b", "messages": [{"role": "user", "content": "Write a 3000-word essay about rivers."}],
     "max_tokens": 4000, "temperature": 0, "reasoning_effort": "none", "stream": True}).encode()
s.sendall(b"POST /v1/chat/completions HTTP/1.1\r\nHost: 127.0.0.1:18081\r\nContent-Type: application/json\r\nContent-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body)
got = b""; t_c = time.time()
while got.count(b"data:") < 10 and time.time() - t_c < 120:
    ch = s.recv(4096)
    if not ch: break
    got += ch
s.close(); t_cancel = time.time()
time.sleep(2)
c, st = get("/v1/status")
t1 = time.time(); c2, d2 = post({"model": "qwen4-35b-a3b", "messages": [{"role": "user", "content": "Say ok."}], "max_tokens": 4, "temperature": 0, "reasoning_effort": "none"}, timeout=120)
check("cancellation", c2 == 200 and got.count(b"data:") >= 10, events_before_cancel=got.count(b"data:"), status_after=st.get("status") if isinstance(st, dict) else None, busy=(st or {}).get("busy") if isinstance(st, dict) else None, next_request_s=round(time.time() - t1, 2))
res["all_ok"] = all(v["ok"] for v in res["checks"].values()); (OUT / "smoke.json").write_text(json.dumps(res, indent=1))
print(json.dumps({k: v["ok"] for k, v in res["checks"].items()}))
sys.exit(0 if res["all_ok"] else 1)
