#!/usr/bin/env python3
"""LV-05: run named L6 corpus tasks against one engine, one fresh server per (arm, task, repetition), with the QSA selection trace
(BASALT_QWEN4_QSA_TRACE) and the block-score trace (BASALT_QWEN4_QSA_SCORE_TRACE, engine patch lv05dbg) on.
Writes OUT/<arm>/<task>/rep<k>/{response.json,qsa.trace,score.trace,server.out,boot.json}.  response.json holds the engine's reply
(content, reasoning, tool calls, usage) and the generated text's token ids from the engine's own /tokenize.
Runs on esnixi under a gpuq job (stdlib only).
  --arm NAME=EXTRA_FLAGS   repeatable, e.g. --arm fp32= --arm fp8=--indexer-fp8
Server flags follow the corpus run (qlib.server_cmd): --max-context 149504 --kv nvfp4 --greedy --vram-reserve-mib 1024; --spec 0 by default
(FP32 outputs of spec 0 and spec 8 are byte-identical in the OVERCLOCK/AFTERSHOCK corpus runs, 185 of 185)."""
import argparse, gzip, json, os, pathlib, shlex, signal, subprocess, time, urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True)
ap.add_argument("--work", required=True, help="work-qwen4.jsonl.gz of the corpus (bodies of the L6 tasks)"); ap.add_argument("--out", required=True)
ap.add_argument("--tasks", required=True); ap.add_argument("--arm", action="append", required=True)
ap.add_argument("--repeat", type=int, default=1); ap.add_argument("--port", type=int, default=18511)
ap.add_argument("--ctx", type=int, default=149504); ap.add_argument("--spec", default="0"); ap.add_argument("--drafter", default="dflash2")
ap.add_argument("--windows", type=int, default=192, help="QSA windows traced (a multiple of 64: the selection trace flushes every 64)")
a = ap.parse_args()
OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
U = f"http://127.0.0.1:{a.port}"


def post(path, body, timeout=7200):
    req = urllib.request.Request(U + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=timeout))


bodies = {}
want = a.tasks.split(",")
for line in gzip.open(a.work, "rt"):
    r = json.loads(line)
    if r["id"] in want:
        bodies[r["id"]] = r["body"] if isinstance(r["body"], dict) else json.loads(r["body"])
missing = [t for t in want if t not in bodies]
if missing:
    raise SystemExit(f"tasks not in the work file: {missing}")


def serve(cmd, env, d):
    f = open(d / "server.out", "w")
    p = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, env=env, start_new_session=True)
    t0 = time.monotonic()
    while True:
        if p.poll() is not None:
            raise SystemExit(f"server exited (see {d}/server.out)")
        try:
            if json.load(urllib.request.urlopen(U + "/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded":
                return p, f, round(time.monotonic() - t0, 1)
        except Exception:
            pass
        if time.monotonic() - t0 > 900:
            raise SystemExit("not loaded")
        time.sleep(0.5)


def stop(p, f):
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(p.pid, sig)
        except ProcessLookupError:
            break
        try:
            p.wait(timeout=90)
            break
        except subprocess.TimeoutExpired:
            continue
    f.close()


def gen_text(msg):
    parts = [msg.get("reasoning_content") or msg.get("reasoning") or "", msg.get("content") or ""]
    for tc in msg.get("tool_calls") or []:
        fn = tc.get("function", {})
        parts.append(fn.get("name", "") + fn.get("arguments", ""))
    return "".join(parts)


index = []
for arm in a.arm:
    name, _, extra = arm.partition("=")
    for task in want:
        for k in range(a.repeat):
            d = OUT / name / task / f"rep{k}"
            d.mkdir(parents=True, exist_ok=True); (d / "home").mkdir(exist_ok=True)
            cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", str(a.ctx),
                   "--max-running", "1", "--spec", a.spec, "--kv", "nvfp4", "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024"]
            if a.spec != "0":
                cmd += ["--drafter", a.drafter]
            cmd += shlex.split(extra)
            env = dict(os.environ, HOME=str(d / "home"), BASALT_QWEN4_QSA_TRACE=str(d / "qsa.trace"), BASALT_QWEN4_QSA_TRACE_MAX=str(a.windows),
                       BASALT_QWEN4_QSA_SCORE_TRACE=str(d / "score.trace"), BASALT_QWEN4_QSA_SCORE_TRACE_MAX=str(a.windows))
            p, f, boot_s = serve(cmd, env, d)
            rec = {"arm": name, "task": task, "rep": k, "cmd": cmd, "boot_s": boot_s,
                   "env": {x: y for x, y in env.items() if x.startswith("BASALT_")}}
            try:
                t1 = time.time()
                r = post("/v1/chat/completions", bodies[task])
                msg = r["choices"][0]["message"]
                rec.update({"seconds": round(time.time() - t1, 2), "usage": r.get("usage"), "finish": r["choices"][0].get("finish_reason"), "message": msg})
                txt = gen_text(msg)
                try:
                    rec["gen_token_ids"] = post("/tokenize", {"content": txt, "parse_special": True}, 600)["tokens"]
                except Exception as e:   # recorded, not fatal: the text itself is kept
                    rec["tokenize_error"] = repr(e)
            finally:
                stop(p, f)
            rec["banner_lines"] = [l.rstrip() for l in open(d / "server.out", errors="replace") if any(w in l.lower() for w in ("indexer", "qsa_trace", "qsa_score_trace", "kv ", "experts"))][:40]
            (d / "response.json").write_text(json.dumps(rec, indent=1))
            index.append({"arm": name, "task": task, "rep": k, "dir": str(d), "seconds": rec.get("seconds"), "finish": rec.get("finish")})
            print(json.dumps(index[-1]), flush=True)
(OUT / "index.json").write_text(json.dumps(index, indent=1))
