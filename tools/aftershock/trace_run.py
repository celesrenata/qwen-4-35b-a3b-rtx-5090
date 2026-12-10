#!/usr/bin/env python3
"""AS-04 tiered KV research: one server run with BASALT_QWEN4_QSA_TRACE set, real long prompts made of Basalt source files
(--corpus dir), each request a code-reading question that needs the context. Sessions: --sessions N concurrent requests, each
with its own file set sized to --tokens prompt tokens (engine count), --max-tokens output. Writes OUT/run.json (usage, timing per
request); the trace goes where BASALT_QWEN4_QSA_TRACE points."""
import argparse, concurrent.futures as cf, json, os, pathlib, shlex, signal, subprocess, time, urllib.request
ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--corpus", required=True); ap.add_argument("--port", type=int, default=18503); ap.add_argument("--ctx", type=int, default=262144)
ap.add_argument("--sessions", type=int, default=1); ap.add_argument("--tokens", type=int, default=120000); ap.add_argument("--max-tokens", type=int, default=768)
ap.add_argument("--spec", default="8"); ap.add_argument("--drafter", default="dflash2"); ap.add_argument("--extra", default="")
a = ap.parse_args(); OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
U = f"http://127.0.0.1:{a.port}"
def post(path, body, timeout=7200):
    return json.load(urllib.request.urlopen(urllib.request.Request(U + path, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=timeout))
files = sorted(p for p in pathlib.Path(a.corpus).rglob("*") if p.is_file() and p.suffix in (".cpp", ".cu", ".hpp", ".cuh", ".inc", ".md", ".h"))
QUESTIONS = ["Explain, citing the functions and files above, how a verify window's results are committed and what happens to the rows a window does not keep.",
             "Using the files above, describe how the QSA sparse attention selects which cached cells a decode row attends to, and which buffers hold the selection.",
             "From the code above, list every place where an expert cache slot can be evicted or refilled during decode, with the file and function for each.",
             "Using only the files above, explain how a conversation checkpoint is saved and restored, including what must be synchronised first.",
             "Read the code above and describe the life of a request from the HTTP handler to the first generated token, naming the functions on the way.",
             "Based on the files above, explain how the DFlash2 drafter's ring of past positions is maintained and what bounds its floor."]
def build(i, target):
    # files in an order that differs per session, appended until the engine's count reaches the target
    order = files[i * 97 % len(files):] + files[:i * 97 % len(files)]
    parts, est = [], 0
    for p in order:
        t = p.read_text(errors="replace")
        parts.append(f"=== FILE {p.relative_to(a.corpus)} ===\n{t}")
        est += len(t) / 3.2
        if est > target * 1.15: break
    q = QUESTIONS[i % len(QUESTIONS)]
    def msg(k): return [{"role": "user", "content": "\n\n".join(parts[:k]) + "\n\n" + q}]
    lo, hi = 1, len(parts)
    while lo < hi:   # the most files that fit the target
        mid = (lo + hi + 1) // 2
        c = post("/v1/messages/count_tokens", {"model": "x", "max_tokens": 1, "messages": msg(mid)})["input_tokens"]
        if c <= target: lo = mid
        else: hi = mid - 1
    return msg(lo)
d = OUT / "server"; d.mkdir(exist_ok=True); (d / "home").mkdir(exist_ok=True)
cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", str(a.ctx),
       "--max-running", str(max(1, a.sessions)), "--spec", a.spec, "--kv", "nvfp4", "--greedy", "--gpu", "0"] + (["--drafter", a.drafter] if a.drafter and a.spec != "0" else []) + shlex.split(a.extra)
f = open(d / "server.out", "w")
p = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, env=dict(os.environ, HOME=str(d / "home")), start_new_session=True)
res = {"cmd": cmd, "env": {k: v for k, v in os.environ.items() if k.startswith("BASALT_")}, "requests": []}
try:
    t0 = time.monotonic()
    while True:
        if p.poll() is not None: raise SystemExit("server exited")
        try:
            if json.load(urllib.request.urlopen(U + "/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": break
        except Exception: pass
        if time.monotonic() - t0 > 900: raise SystemExit("not loaded")
        time.sleep(0.5)
    msgs = [build(i, a.tokens) for i in range(a.sessions)]
    def one(i):
        t1 = time.time()
        r = post("/v1/chat/completions", {"messages": msgs[i], "temperature": 0, "max_tokens": a.max_tokens, "reasoning_effort": "none", "stream": False})
        return {"i": i, "usage": r.get("usage"), "finish": r["choices"][0].get("finish_reason"), "s": round(time.time() - t1, 2), "head": (r["choices"][0]["message"].get("content") or "")[:200]}
    with cf.ThreadPoolExecutor(a.sessions) as ex: res["requests"] = list(ex.map(one, range(a.sessions)))
finally:
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
        try: os.killpg(p.pid, sig)
        except ProcessLookupError: break
        try: p.wait(timeout=60); break
        except subprocess.TimeoutExpired: continue
    f.close()
    (OUT / "run.json").write_text(json.dumps(res, indent=1))
print(json.dumps([{k: r[k] for k in ("i", "finish", "s")} | {"usage": r["usage"]} for r in res["requests"]]))
