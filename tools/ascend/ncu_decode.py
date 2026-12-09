#!/usr/bin/env python3
"""ASCEND-02: Nsight Compute detail of the kernels that nsys showed on the decode critical path (GDN mid kernel, INT8 head gemv), one pack, spec 0, one session.
The server runs under `ncu` filtered to the named kernels; a few decode steps are profiled (the kernels are replayed, so wall time is meaningless, the
per-kernel metrics are what is kept): duration, DRAM and L2 throughput as a percent of peak, achieved occupancy, registers, grid/block, waves. Output: report.ncu-rep,
details.csv (ncu --page details), summary.json. Runs inside a gpuq job."""
import argparse, json, os, pathlib, signal, subprocess, time, urllib.request
ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True); ap.add_argument("--prof", required=True)
ap.add_argument("--out", required=True); ap.add_argument("--tag", required=True); ap.add_argument("--ncu", required=True); ap.add_argument("--port", type=int, default=18481)
ap.add_argument("--kernels", default="regex:mkmid_a3b|gemv_kernel<\\(int\\)1>|grouped_up_kernel|k_mid"); ap.add_argument("--skip", type=int, default=200); ap.add_argument("--count", type=int, default=12)
a = ap.parse_args()
OUT = pathlib.Path(a.out) / a.tag; OUT.mkdir(parents=True, exist_ok=True); home = OUT / "home"; home.mkdir(exist_ok=True)
PROMPT = "Write a Python function merge_intervals(intervals) that merges overlapping closed intervals and returns them sorted. Reply with code only."
def post(n):
    body = {"messages": [{"role": "user", "content": PROMPT}], "temperature": 0, "max_tokens": n, "reasoning_effort": "none", "stream": False}
    r = urllib.request.Request(f"http://127.0.0.1:{a.port}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=1800))["usage"]["completion_tokens"]
rep = OUT / "report"
cmd = [a.ncu, "--target-processes", "all", "--kernel-name", a.kernels, "--launch-skip", str(a.skip), "--launch-count", str(a.count), "--graph-profiling", "node",
       "--section", "SpeedOfLight", "--section", "MemoryWorkloadAnalysis", "--section", "LaunchStats", "--section", "Occupancy", "--section", "WarpStateStats", "-f", "-o", str(rep), "--",
       a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", "16384", "--greedy", "--gpu", "0",
       "--eos-ids", "248046,248044", "--kv", "nvfp4", "--expert-profile", a.prof, "--max-running", "1", "--prefill", "256", "--spec", "0"]
out = open(OUT / "server.out", "w")
p = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, env=dict(os.environ, HOME=str(home)), start_new_session=True)
res = {"tag": a.tag, "pack": a.pack, "cmd": cmd}
t0 = time.monotonic(); ok = False
while time.monotonic() - t0 < 1500:
    if p.poll() is not None: break
    try:
        if json.load(urllib.request.urlopen(f"http://127.0.0.1:{a.port}/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": ok = True; break
    except Exception: pass
    time.sleep(2)
res["loaded"] = ok
try:
    if ok:
        res["tokens"] = post(48)   # enough decode steps for skip + count profiled kernel launches (each step launches several)
finally:
    for s in (signal.SIGINT, signal.SIGTERM):
        try: os.killpg(p.pid, s)
        except ProcessLookupError: break
        try: p.wait(timeout=240); break
        except subprocess.TimeoutExpired: continue
    else:
        try: os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError: pass
    out.close()
res["rep_exists"] = pathlib.Path(str(rep) + ".ncu-rep").exists()
if res["rep_exists"]:
    with open(OUT / "details.csv", "w") as f:
        r = subprocess.run([a.ncu, "-i", str(rep) + ".ncu-rep", "--page", "details", "--csv"], stdout=f, stderr=subprocess.PIPE, text=True); res["details_rc"] = r.returncode; res["details_err"] = r.stderr[-300:]
(OUT / "summary.json").write_text(json.dumps(res, indent=1))
print(a.tag, {k: v for k, v in res.items() if k != "cmd"})
