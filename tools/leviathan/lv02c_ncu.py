#!/usr/bin/env python3
"""LV-02C: Nsight Compute counters of the expert kernels in lv02_expert_bench (inside a gpuq job).
  lv02c_ncu.py --bench BIN --ncu NCU --out DIR [--rows 8,24] [--layers 4] [--count 300] [--skip 0]
The bench is a plain, deterministic process (the control's native_expert_grouped and the candidates on one plan at a time), so kernel replay works where the
engine server's silence watchdog killed it (jobs lv02a-ncu, -ncu2, -ncu3).  Kept per launch: lts__t_sector_hit_rate (L2 hit %), L2 read sectors and read misses
(a miss is a 32-byte read from device memory; dram__bytes_read.sum is n/a on this card and driver), dram__sectors_read.sum where available, lts__t_bytes.sum, gpu__time_duration.sum.  Output: ncu.csv, summary.json: per kernel name, launches, mean L2 hit rate, DRAM bytes, DRAM GB/s (replayed kernels: the
time is the replay's own measurement of one pass).  A sampled table, not per window."""
import argparse, csv, io, json, pathlib, statistics, subprocess
ap = argparse.ArgumentParser()
ap.add_argument("--bench", required=True); ap.add_argument("--ncu", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--rows", default="8,24"); ap.add_argument("--layers", type=int, default=4); ap.add_argument("--count", type=int, default=300); ap.add_argument("--skip", type=int, default=0)
a = ap.parse_args()
OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
M = "lts__t_sector_hit_rate.pct,lts__t_sectors_op_read.sum,lts__t_sectors_op_read_lookup_miss.sum,dram__sectors_read.sum,lts__t_bytes.sum,gpu__time_duration.sum"
cmd = [a.ncu, "--target-processes", "all", "--launch-skip", str(a.skip), "--launch-count", str(a.count), "--metrics", M, "--csv", "-f", "--log-file", str(OUT / "ncu.csv"), "--",
       a.bench, "--rows", a.rows, "--layers", str(a.layers), "--reps", "1"]
p = subprocess.run(cmd, capture_output=True, text=True, timeout=3000)
(OUT / "bench.out").write_text(p.stdout + p.stderr)
txt = (OUT / "ncu.csv").read_text(errors="replace") if (OUT / "ncu.csv").exists() else ""
start = txt.find('"ID"')
rows = list(csv.DictReader(io.StringIO(txt[start:]))) if start >= 0 else []
per = {}
for r in rows:
    try: v = float(r["Metric Value"].replace(",", ""))
    except (KeyError, ValueError): continue
    per.setdefault((r["ID"], r["Kernel Name"]), {})[r["Metric Name"]] = (v, r.get("Metric Unit", ""))
kern = {}
for (_, name), m in per.items():
    need = ("lts__t_sector_hit_rate.pct", "lts__t_sectors_op_read.sum", "lts__t_sectors_op_read_lookup_miss.sum", "gpu__time_duration.sum")
    if any(n not in m for n in need): continue
    t, tu = m["gpu__time_duration.sum"]; t *= {"nsecond": 1e-9, "usecond": 1e-6, "msecond": 1e-3, "second": 1}.get(tu, 1e-9)
    miss_b = m["lts__t_sectors_op_read_lookup_miss.sum"][0] * 32.0; read_b = m["lts__t_sectors_op_read.sum"][0] * 32.0
    k = kern.setdefault(name[:90], {"launches": 0, "l2": [], "read": [], "miss": [], "gbs": [], "us": []})
    k["launches"] += 1; k["l2"].append(m["lts__t_sector_hit_rate.pct"][0]); k["read"].append(read_b); k["miss"].append(miss_b)
    k["gbs"].append(miss_b / t / 1e9 if t > 0 else 0.0); k["us"].append(t * 1e6)
res = {"cmd": cmd, "rc": p.returncode, "kernels": {n: {"launches": k["launches"], "l2_hit_pct_mean": round(statistics.mean(k["l2"]), 2), "l2_read_mb_mean": round(statistics.mean(k["read"]) / 1e6, 3),
                                                       "l2_miss_read_mb_mean": round(statistics.mean(k["miss"]) / 1e6, 3), "miss_gb_s_mean": round(statistics.mean(k["gbs"]), 1),
                                                       "us_mean": round(statistics.mean(k["us"]), 2)} for n, k in kern.items()}}
res["profiled_launches"] = sum(k["launches"] for k in kern.values())
(OUT / "summary.json").write_text(json.dumps(res, indent=1))
for n, k in sorted(res["kernels"].items(), key=lambda kv: -kv[1]["l2_miss_read_mb_mean"] * kv[1]["launches"]):
    print(f"{n[:70]:70s} n={k['launches']:3d} L2 hit {k['l2_hit_pct_mean']:5.1f}%  read {k['l2_read_mb_mean']:8.2f} MB  from DRAM {k['l2_miss_read_mb_mean']:8.2f} MB  {k['miss_gb_s_mean']:7.1f} GB/s  {k['us_mean']:8.1f} us")
print(json.dumps({"profiled": res["profiled_launches"], "rc": p.returncode}))
