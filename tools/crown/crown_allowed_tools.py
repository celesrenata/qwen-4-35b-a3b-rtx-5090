#!/usr/bin/env python3
"""CROWN base: live Responses allowed_tools request (#2148) against the engine under test (gpuq job step).
Starts `basalt serve` (resident NVFP4 K/V, --spec 0, greedy), then POSTs /v1/responses with two declared function tools and
tool_choice {type: allowed_tools, mode: required, tools: [get_forecast]}, plus an invalid choice (undeclared tool).
Verdict pass only when: the server's own command line (cmd.txt, written from the Popen argv) runs --engine; the valid request is HTTP 200,
reply.tool_choice.type is allowed_tools and the output holds a function_call item named get_forecast with JSON arguments, and no call to
get_time; the invalid request is HTTP 400 with error.param tool_choice.tools[0]. Last line: VERDICT pass|fail."""
import argparse, json, os, pathlib, shlex, signal, subprocess, time, urllib.request, urllib.error
ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True)
ap.add_argument("--out", required=True); ap.add_argument("--port", type=int, default=18533)
a = ap.parse_args(); OUT = pathlib.Path(a.out); (OUT / "home").mkdir(parents=True, exist_ok=True)
U = f"http://127.0.0.1:{a.port}"
cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", "16384",
       "--max-running", "2", "--spec", "0", "--kv", "nvfp4", "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024", "--prompt-cache", "2"]
(OUT / "cmd.txt").write_text(" ".join(shlex.quote(x) for x in cmd) + "\n")
f = open(OUT / "server.out", "w")
p = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, env=dict(os.environ, HOME=str(OUT / "home")), start_new_session=True)
def post(body):
    r = urllib.request.Request(U + "/v1/responses", json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        resp = urllib.request.urlopen(r, timeout=900); return resp.status, json.load(resp)
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")
res = {"engine": a.engine}; ok = {}
try:
    t0 = time.monotonic()
    while True:
        if p.poll() is not None: raise SystemExit(f"server exited rc={p.returncode}")
        if time.monotonic() - t0 > 1500: raise SystemExit("not loaded")
        try:
            if json.load(urllib.request.urlopen(U + "/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": break
        except Exception: pass
        time.sleep(0.5)
    tools = [{"type": "function", "name": "get_forecast", "description": "Get the weather forecast for a city.",
              "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}},
             {"type": "function", "name": "get_time", "description": "Get the current time in a city.",
              "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}}]
    code, r = post({"model": "basalt", "input": "What is the weather forecast for Paris? Use a tool.", "tools": tools, "temperature": 0,
                    "max_output_tokens": 256, "reasoning": {"effort": "none"},
                    "tool_choice": {"type": "allowed_tools", "mode": "required", "tools": [{"type": "function", "name": "get_forecast"}]}})
    calls = [o for o in r.get("output", []) if o.get("type") == "function_call"]
    res["valid"] = {"http": code, "tool_choice": r.get("tool_choice"), "calls": calls, "status": r.get("status")}
    ok["valid_200"] = code == 200
    ok["tool_choice_echoed"] = (r.get("tool_choice") or {}).get("type") == "allowed_tools"
    def args_ok(c):
        try: return isinstance(json.loads(c.get("arguments", "")), dict)
        except ValueError: return False
    ok["calls_get_forecast_only"] = len(calls) >= 1 and all(c.get("name") == "get_forecast" and args_ok(c) for c in calls)
    code, r = post({"model": "basalt", "input": "Weather?", "tools": tools[:1],
                    "tool_choice": {"type": "allowed_tools", "mode": "auto", "tools": [{"type": "function", "name": "not_declared"}]}})
    res["invalid"] = {"http": code, "error": r.get("error")}
    ok["invalid_400"] = code == 400 and (r.get("error") or {}).get("param") == "tool_choice.tools[0]"
finally:
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
        try: os.killpg(p.pid, s)
        except ProcessLookupError: break
        try: p.wait(timeout=90); break
        except subprocess.TimeoutExpired: continue
    f.close()
ok["server_cmd_runs_engine"] = (OUT / "cmd.txt").read_text().split()[0] == a.engine + "/bin/basalt"
res["ok"] = ok; res["verdict"] = "pass" if all(ok.values()) else "fail"
(OUT / "allowed_tools.json").write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1)); print("VERDICT", res["verdict"])
