#!/usr/bin/env python3
"""ASCEND-02: per-kernel GPU time of native decode for one pack, from Nsight Systems, inside a gpuq job on esnixi.
The server runs under `nsys launch` (CUDA trace, graph nodes traced); the capture is started after the load and one warm-up request, covers N timed requests
of fixed greedy decode (spec 0, one session), then stopped. Output: kernels.csv (cuda_gpu_kern_sum: name, total time, instances), gaps.csv (the GPU idle time inside the
capture from cuda_gpu_trace), summary.json with tokens generated in the capture, so total kernel time per token and idle time per token follow. The traced run is slower than
an untraced one; the untraced rate is measured by decode_profile.py, and kernel durations (not wall time) are what is attributed."""
import argparse, json, os, pathlib, shlex, signal, subprocess, time, urllib.request
ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True); ap.add_argument("--prof", required=True)
ap.add_argument("--out", required=True); ap.add_argument("--tag", required=True); ap.add_argument("--nsys", required=True); ap.add_argument("--port", type=int, default=18471)
ap.add_argument("--graph-trace", default="node"); ap.add_argument("--spec", default="0"); ap.add_argument("--drafter", default=""); ap.add_argument("--reqs", type=int, default=3); ap.add_argument("--max-tokens", type=int, default=256)
ap.add_argument("--extra", default="")   # more server flags (AS-02: --exp ple_dev=1)
a = ap.parse_args()
OUT = pathlib.Path(a.out) / a.tag; OUT.mkdir(parents=True, exist_ok=True); home = OUT / "home"; home.mkdir(exist_ok=True)
PROMPT = "Write a Python function merge_intervals(intervals) that merges overlapping closed intervals and returns them sorted, with a docstring and three doctest examples. Reply with code only."
def post():
    body = {"messages": [{"role": "user", "content": PROMPT}], "temperature": 0, "max_tokens": a.max_tokens, "reasoning_effort": "none", "stream": False}
    r = urllib.request.Request(f"http://127.0.0.1:{a.port}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=900))["usage"]["completion_tokens"]
sess = f"asc{a.tag}"
cmd = [a.nsys, "launch", f"--session-new={sess}", "--trace=cuda", "--cuda-graph-trace=" + a.graph_trace, "--",
       a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", "16384", "--greedy", "--gpu", "0",
       "--eos-ids", "248046,248044", "--kv", "nvfp4", "--expert-profile", a.prof, "--max-running", "1", "--prefill", "256", "--spec", a.spec] + (["--drafter", a.drafter] if a.drafter else []) + shlex.split(a.extra)
out = open(OUT / "server.out", "w")
p = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, env=dict(os.environ, HOME=str(home)), start_new_session=True)
res = {"tag": a.tag, "pack": a.pack, "cmd": cmd}
t0 = time.monotonic(); ok = False
while time.monotonic() - t0 < 900:
    if p.poll() is not None: break
    try:
        if json.load(urllib.request.urlopen(f"http://127.0.0.1:{a.port}/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": ok = True; break
    except Exception: pass
    time.sleep(1)
res["loaded"] = ok
try:
    if ok:
        post(); post()   # warm-up outside the capture
        rep = OUT / "decode"
        r = subprocess.run([a.nsys, "start", f"--session={sess}", "-o", str(rep), "--force-overwrite=true"], capture_output=True, text=True); res["start_rc"] = r.returncode; res["start_err"] = r.stderr[-300:]
        toks = sum(post() for _ in range(a.reqs)); res["tokens_in_capture"] = toks
        r = subprocess.run([a.nsys, "stop", f"--session={sess}"], capture_output=True, text=True); res["stop_rc"] = r.returncode; res["stop_err"] = r.stderr[-300:]
finally:
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
        try: os.killpg(p.pid, s)
        except ProcessLookupError: break
        try: p.wait(timeout=90); break
        except subprocess.TimeoutExpired: continue
    out.close()
rep = OUT / "decode.nsys-rep"
res["rep_exists"] = rep.exists()
if rep.exists():
    for name, report in (("kernels", "cuda_gpu_kern_sum"), ("trace", "cuda_gpu_trace")):
        with open(OUT / f"{name}.csv", "w") as f:
            r = subprocess.run([a.nsys, "stats", "--report", report, "--format", "csv", "--force-export=true", str(rep)], stdout=f, stderr=subprocess.PIPE, text=True)
            res[f"stats_{name}_rc"] = r.returncode; res[f"stats_{name}_err"] = r.stderr[-300:]
(OUT / "summary.json").write_text(json.dumps(res, indent=1))
print(a.tag, {k: v for k, v in res.items() if k not in ("cmd",)})
