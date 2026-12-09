#!/usr/bin/env python3
"""Serving-layer latency probe (hypothesis H9 of docs/nightwatch/SERVE_LATENCY.md). Runs on esnixi inside a gpuq job.

Hypothesis: `basalt serve` answers /health as soon as the Python layer is up, while the engine is still loading; a client that sends its first
request right after /health waits for the rest of the engine start (the constant 5.3 to 6.0 s of SERVING_PATH.md section 5.1, independent of the
prompt length), and a request to a loaded server pays no such cost.
Per cell (fresh server process): A = first request immediately after /health; B = wait until /v1/models reports status.value == "loaded", then the
same requests. Requests: R1 first, R2 back to back, R3 after a 5 s idle gap, R4 after 45 s idle, R5 streaming (time to first byte and to first
content chunk), R6 an 8K-token prompt cold, R7 the same prompt again (prompt cache). Everything is unprofiled wall time from the client plus the
engine's own timestamps (engine log) for alignment.
"""
import argparse, json, os, pathlib, re, signal, subprocess, time, urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True)
ap.add_argument("--prof", required=True); ap.add_argument("--out", required=True); ap.add_argument("--port", type=int, default=18421)
a = ap.parse_args()
OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
FILL = "\n".join(f"Line {i}: the quarterly report for unit {i % 17} lists {i * 7 % 101} items and {i * 13 % 89} exceptions." for i in range(380))


def url(p): return f"http://127.0.0.1:{a.port}{p}"


def chat(content, max_tokens=8, stream=False):
    body = {"messages": [{"role": "user", "content": content}], "temperature": 0, "max_tokens": max_tokens, "reasoning_effort": "none", "stream": stream}
    r = urllib.request.Request(url("/v1/chat/completions"), json.dumps(body).encode(), {"Content-Type": "application/json"})
    t0 = time.monotonic()
    resp = urllib.request.urlopen(r, timeout=900)
    if not stream:
        d = json.load(resp); return {"wall_s": round(time.monotonic() - t0, 3), "completion_tokens": d.get("usage", {}).get("completion_tokens"), "prompt_tokens": d.get("usage", {}).get("prompt_tokens")}
    first_byte = time.monotonic() - t0; first_content = None; n = 0
    for line in resp:
        if line.startswith(b"data: ") and b"[DONE]" not in line:
            try: ch = json.loads(line[6:])["choices"][0]["delta"]
            except Exception: continue
            if ch.get("content") and first_content is None: first_content = time.monotonic() - t0
            n += 1
    return {"wall_s": round(time.monotonic() - t0, 3), "first_byte_s": round(first_byte, 3), "first_content_s": round(first_content, 3) if first_content else None, "chunks": n}


def cell(name, wait_loaded):
    d = OUT / name; d.mkdir(exist_ok=True); home = d / "home"; home.mkdir(exist_ok=True)
    cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", "32768", "--greedy", "--gpu", "0",
           "--eos-ids", "248046,248044", "--spec", "4", "--drafter", "mtp", "--kv", "nvfp4", "--expert-profile", a.prof, "--max-running", "1", "--prefill", "256"]
    out = open(d / "server.out", "w")
    t0 = time.monotonic()
    p = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, env=dict(os.environ, HOME=str(home)), start_new_session=True)
    r = {"cell": name, "wait_for_loaded": wait_loaded, "start_wall": time.strftime("%H:%M:%S"), "steps": {}}
    try:
        while time.monotonic() - t0 < 600:
            try: urllib.request.urlopen(url("/health"), timeout=2); break
            except Exception: time.sleep(0.2)
        r["health_ok_s"] = round(time.monotonic() - t0, 2)
        if wait_loaded:
            while time.monotonic() - t0 < 600:
                try:
                    st = json.load(urllib.request.urlopen(url("/v1/models"), timeout=5))["data"][0].get("status", {}).get("value")
                    r.setdefault("models_status_trace", []).append([round(time.monotonic() - t0, 2), st])
                    if st == "loaded": break
                except Exception: pass
                time.sleep(0.5)
            r["loaded_s"] = round(time.monotonic() - t0, 2)
        else:   # also record what /v1/models says right after /health, without waiting
            try: r["models_status_at_health"] = json.load(urllib.request.urlopen(url("/v1/models"), timeout=5))["data"][0].get("status", {}).get("value")
            except Exception as ex: r["models_status_at_health"] = repr(ex)
        S = r["steps"]
        S["R1_first"] = chat("Say hi.")
        S["R2_next"] = chat("Say hi again.")
        time.sleep(5); S["R3_after_5s_idle"] = chat("Say hi a third time.")
        time.sleep(45); S["R4_after_45s_idle"] = chat("Say hi a fourth time.")
        S["R5_stream"] = chat("Count to five.", max_tokens=24, stream=True)
        S["R6_8K_cold"] = chat("Summarise the first and last line.\n" + FILL, max_tokens=24)
        S["R7_8K_cached"] = chat("Summarise the first and last line.\n" + FILL, max_tokens=24)
    finally:
        for s in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
            try: os.killpg(p.pid, s)
            except ProcessLookupError: break
            try: p.wait(timeout=60); break
            except subprocess.TimeoutExpired: continue
        out.close()
    logs = sorted(home.glob(".cache/basalt/*/engine.log"), key=lambda x: x.stat().st_mtime)
    if logs:
        lines = logs[-1].read_text(errors="replace").splitlines()
        r["engine_log_marks"] = [l[:170] for l in lines if re.search(r"loaded|warmed|with everything loaded|serve: prompt \d+ tokens", l)][:14]
    (d / "result.json").write_text(json.dumps(r, indent=1))
    return r


res = [cell("A-immediate", False), cell("B-after-loaded", True)]
(OUT / "probe.json").write_text(json.dumps(res, indent=1))
for r in res:
    print(r["cell"], "health", r["health_ok_s"], "loaded", r.get("loaded_s"), {k: v["wall_s"] for k, v in r["steps"].items()})
