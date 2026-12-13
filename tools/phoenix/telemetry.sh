#!/usr/bin/env bash
# PHOENIX telemetry sampler (directive section 9): once per second, GPU SM/memory clock, temperature, power, throttle reasons,
# utilisation, VRAM used, and host MemAvailable/SwapFree, into OUT/telemetry.csv. Usage: telemetry.sh start OUT | stop OUT | summary OUT
# Sourced or run from a gpuq job; `start` backgrounds the sampler and writes its pid to OUT/telemetry.pid.
set -u
cmd=${1:?start|stop|summary}; out=${2:?out dir}
case $cmd in
  start)
    mkdir -p "$out"
    ( echo "ts,sm_mhz,mem_mhz,temp_c,power_w,throttle,util_pct,vram_mib,host_avail_mib,swap_free_mib" > "$out/telemetry.csv"
      while :; do
        g=$(nvidia-smi --query-gpu=clocks.sm,clocks.mem,temperature.gpu,power.draw,clocks_throttle_reasons.active,utilization.gpu,memory.used --format=csv,noheader,nounits 2>/dev/null | head -1 | tr -d ' ')
        h=$(awk '/^MemAvailable/{a=$2} /^SwapFree/{s=$2} END{printf "%d,%d", a/1024, s/1024}' /proc/meminfo)
        echo "$(date +%s),$g,$h" >> "$out/telemetry.csv"; sleep 1
      done ) &
    echo $! > "$out/telemetry.pid";;
  stop)
    [ -f "$out/telemetry.pid" ] && kill "$(cat "$out/telemetry.pid")" 2>/dev/null; rm -f "$out/telemetry.pid"
    bash "$0" summary "$out";;
  summary)
    python3 - "$out/telemetry.csv" > "$out/telemetry_summary.json" <<'PY'
import csv, json, statistics, sys
rows = list(csv.DictReader(open(sys.argv[1])))
def col(k): return [float(r[k]) for r in rows if r.get(k) not in (None, "", "[N/A]") and r[k].replace(".", "", 1).isdigit()]
busy = [r for r in rows if r.get("util_pct", "0").isdigit() and int(r["util_pct"]) >= 50]
def med(xs): return statistics.median(xs) if xs else None
out = {"samples": len(rows), "busy_samples": len(busy),
       "sm_mhz_median_busy": med([float(r["sm_mhz"]) for r in busy if r["sm_mhz"].isdigit()]),
       "mem_mhz_median_busy": med([float(r["mem_mhz"]) for r in busy if r["mem_mhz"].isdigit()]),
       "temp_c_max": max(col("temp_c") or [0]), "power_w_max": max(col("power_w") or [0]),
       "vram_mib_max": max(col("vram_mib") or [0]), "host_avail_mib_min": min(col("host_avail_mib") or [0]),
       "throttle_reasons_seen": sorted({r["throttle"] for r in rows if r.get("throttle")})}
print(json.dumps(out, indent=1))
PY
    cat "$out/telemetry_summary.json";;
esac
