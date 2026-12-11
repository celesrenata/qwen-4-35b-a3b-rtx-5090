#!/usr/bin/env python3
"""LV-02: Nsight Compute sample of the expert kernels under DFlash2 verification windows (inside a gpuq job). One server (spec 8, dflash2, --max-running N) runs
under `ncu` filtered to the native expert kernels; N concurrent greedy requests produce wide windows; a few launches are profiled (kernels replayed, wall time
meaningless). Kept per launch: lts__t_sector_hit_rate (L2 hit %), dram__bytes_read.sum, lts__t_bytes.sum, gpu__time_duration.sum, grid. Output: ncu.csv, summary.json.
The summary is a sampled table: per kernel name, launches, mean L2 hit rate, DRAM bytes read, DRAM GB/s; it is not per window."""
import argparse, csv, io, json, os, pathlib, signal, statistics, subprocess, time, urllib.request, concurrent.futures as cf
ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True); ap.add_argument("--prof", required=True)
ap.add_argument("--out", required=True); ap.add_argument("--ncu", required=True); ap.add_argument("--port", type=int, default=18491); ap.add_argument("--conc", type=int, default=6)
ap.add_argument("--kernels", default="regex:native_gu_multi|native_down|native_expert_grouped|grouped_up|grouped_down"); ap.add_argument("--skip", type=int, default=2000)
ap.add_argument("--count", type=int, default=240); ap.add_argument("--extra", default="")
ap.add_argument("--lines", type=int, default=120, help="lines of the prompt: a short prompt keeps the profiled launches in decode windows (a long prompt under ncu outlasts the server's 300 s engine silence)")
a = ap.parse_args()
OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True); home = OUT / "home"; home.mkdir(exist_ok=True)
LINES = "\n".join(f"Line {i}: the quarterly report for unit {i % 17} lists {i * 7 % 101} items and {i * 13 % 89} exceptions." for i in range(a.lines))
def post(n):
    body = {"messages": [{"role": "user", "content": f"[{n}] Report:\n{LINES}\nWrite a long analysis of this report, section by section."}], "temperature": 0,
            "max_tokens": 200, "reasoning_effort": "none", "stream": False}
    r = urllib.request.Request(f"http://127.0.0.1:{a.port}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=3000))["usage"]["completion_tokens"]
M = "lts__t_sector_hit_rate.pct,dram__bytes_read.sum,lts__t_bytes.sum,gpu__time_duration.sum"
cmd = [a.ncu, "--target-processes", "all", "--kernel-name", a.kernels, "--launch-skip", str(a.skip), "--launch-count", str(a.count), "--metrics", M, "--csv", "-f",
       "--log-file", str(OUT / "ncu.csv"), "--",
       a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", "16384", "--greedy", "--gpu", "0",
       "--eos-ids", "248046,248044", "--kv", "nvfp4", "--expert-profile", a.prof, "--max-running", str(a.conc), "--prefill", "4096", "--spec", "8", "--drafter", "dflash2"]
if a.extra: cmd += a.extra.split()
out = open(OUT / "server.out", "w")
p = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, env=dict(os.environ, HOME=str(home)), start_new_session=True)
res = {"cmd": cmd, "conc": a.conc}
t0 = time.monotonic(); ok = False
while time.monotonic() - t0 < 2400:
    if p.poll() is not None: break
    try:
        if json.load(urllib.request.urlopen(f"http://127.0.0.1:{a.port}/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": ok = True; break
    except Exception: pass
    time.sleep(2)
res["loaded"] = ok
try:
    if ok:
        with cf.ThreadPoolExecutor(a.conc) as ex: res["tokens"] = sum(ex.map(post, range(a.conc)))
finally:
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
        try: os.killpg(p.pid, s)
        except ProcessLookupError: break
        try: p.wait(timeout=120); break
        except subprocess.TimeoutExpired: continue
    out.close()
rows = []
txt = (OUT / "ncu.csv").read_text(errors="replace") if (OUT / "ncu.csv").exists() else ""
start = txt.find('"ID"')
if start >= 0: rows = list(csv.DictReader(io.StringIO(txt[start:])))
per = {}
for r in rows:
    try: v = float(r["Metric Value"].replace(",", ""))
    except (KeyError, ValueError): continue
    per.setdefault((r["ID"], r["Kernel Name"]), {})[r["Metric Name"]] = (v, r.get("Metric Unit", ""))
kern = {}
for (_, name), m in per.items():
    if "dram__bytes_read.sum" not in m or "gpu__time_duration.sum" not in m or "lts__t_sector_hit_rate.pct" not in m: continue
    b, bu = m["dram__bytes_read.sum"]; b *= {"byte": 1, "Kbyte": 1e3, "Mbyte": 1e6, "Gbyte": 1e9}.get(bu, 1)
    t, tu = m["gpu__time_duration.sum"]; t *= {"nsecond": 1e-9, "usecond": 1e-6, "msecond": 1e-3, "second": 1}.get(tu, 1e-9)
    k = kern.setdefault(name[:80], {"launches": 0, "l2_hit_pct": [], "dram_bytes": [], "dram_gb_s": []})
    k["launches"] += 1; k["l2_hit_pct"].append(m["lts__t_sector_hit_rate.pct"][0]); k["dram_bytes"].append(b); k["dram_gb_s"].append(b / t / 1e9 if t > 0 else 0.0)
res["kernels"] = {n: {"launches": k["launches"], "l2_hit_pct_mean": round(statistics.mean(k["l2_hit_pct"]), 2), "dram_mb_mean": round(statistics.mean(k["dram_bytes"]) / 1e6, 3),
                      "dram_gb_s_mean": round(statistics.mean(k["dram_gb_s"]), 1)} for n, k in kern.items()}
res["profiled_launches"] = sum(k["launches"] for k in kern.values())
(OUT / "summary.json").write_text(json.dumps(res, indent=1)); print(json.dumps({"loaded": ok, "profiled": res["profiled_launches"], "kernels": list(res["kernels"])}))
