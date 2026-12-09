#!/usr/bin/env python3
"""OVERCLOCK: actual server prefill throughput of one engine, inside a gpuq job. Same boot as the ASCEND-01 harness (max-running 6, max-context 149504, NVFP4 KV).
Cells: one unique prompt of ~8K, 32K and 128K tokens (3 repeats each, max_tokens 1, nothing cached); then six simultaneous unique ~32K prompts (the corpus's start) repeated 3 times.
Reported per cell: wall time and tokens/s from usage.prompt_tokens, and the server's own `done` pp rate. Engine/pack/extra flags as arguments."""
import argparse, concurrent.futures as cf, json, os, pathlib, re, shlex, signal, statistics, subprocess, time, urllib.request, uuid
ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--port", type=int, default=18432); ap.add_argument("--extra", default=""); ap.add_argument("--spec", default="0"); ap.add_argument("--drafter", default="")
a = ap.parse_args(); OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
def prompt(tokens):
    n = int(tokens / 27.0)
    return f"[{uuid.uuid4().hex}] Report.\n" + "\n".join(f"Line {i}: unit {i % 17} lists {i * 7 % 101} items and {i * 13 % 89} exceptions." for i in range(n)) + "\nSay ok."
def ask(tokens):
    body = {"messages": [{"role": "user", "content": prompt(tokens)}], "temperature": 0, "max_tokens": 1, "reasoning_effort": "none", "stream": False}
    r = urllib.request.Request(f"http://127.0.0.1:{a.port}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    t0 = time.monotonic(); d = json.load(urllib.request.urlopen(r, timeout=1800)); w = time.monotonic() - t0
    return {"wall_s": round(w, 3), "prompt_tokens": d["usage"]["prompt_tokens"], "tok_s": round(d["usage"]["prompt_tokens"] / w)}
cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", "149504", "--max-running", "6", "--spec", a.spec, "--kv", "nvfp4",
       "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024"] + (["--drafter", a.drafter] if a.drafter else []) + shlex.split(a.extra)
out = open(OUT / "server.out", "w")
p = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, env=dict(os.environ, HOME=str(OUT / "home")), start_new_session=True)
t0 = time.monotonic(); ok = False
while time.monotonic() - t0 < 900:
    if p.poll() is not None: break
    try:
        if json.load(urllib.request.urlopen(f"http://127.0.0.1:{a.port}/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": ok = True; break
    except Exception: pass
    time.sleep(0.5)
res = {"cmd": cmd, "loaded": ok, "single": {}, "six": []}
try:
    if ok:
        ask(2000)
        for t in (8000, 32000, 128000):
            res["single"][str(t)] = [ask(t) for _ in range(3)]
        for _ in range(3):
            t1 = time.monotonic()
            with cf.ThreadPoolExecutor(6) as ex: rs = list(ex.map(lambda _: ask(32000), range(6)))
            w = time.monotonic() - t1; res["six"].append({"wall_s": round(w, 2), "aggregate_tok_s": round(sum(r["prompt_tokens"] for r in rs) / w), "per_request_wall_s": sorted(r["wall_s"] for r in rs)})
finally:
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
        try: os.killpg(p.pid, s)
        except ProcessLookupError: break
        try: p.wait(timeout=60); break
        except subprocess.TimeoutExpired: continue
    out.close()
txt = (OUT / "server.out").read_text(errors="replace")
res["done_lines"] = [l[:200] for l in txt.splitlines() if " done " in l][:40]
(OUT / "prefill.json").write_text(json.dumps(res, indent=1))
print({k: [x["tok_s"] for x in v] for k, v in res["single"].items()}, [x["aggregate_tok_s"] for x in res["six"]])
