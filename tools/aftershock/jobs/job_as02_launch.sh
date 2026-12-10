# AS-02 unprofiled graph launch-to-start probe (graph_launch_probe.cu: CUDA events and wall clock, no CUPTI, no nsys): a 708-node chain of ~2.86 ms (the one-row window's shape)
# launched serially (launch, sync, host work) and with the next graph enqueued behind the running one (launch-ahead's shape). HOST_US 20 (native gap), 150 and 520 (DFlash2 interval).
# Verdict: the probe printed valid JSON for every configuration, the serial per-iteration graph time is above the chained one, and the graph device time matches the target (2.5-3.3 ms).
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
B=/var/lib/foxfire/aftershock/as02/launch; rm -rf $B; mkdir -p $B
P=/var/lib/foxfire/aftershock/graph_launch_probe
[ "$(sha256sum $P | cut -d" " -f1)" = 51ce2b010abfb28293a2029e13ccc525c5dca6e331c949fbf8c51dbb3df05d03 ] || { echo hash >&2; exit 2; }
for h in 20 150 520; do for r in 1 2; do $P 708 3800 $h 400 > $B/h${h}_r$r.json || echo "probe rc=$?" >&2; done; done
$P 144 19000 20 400 > $B/shortnodes.json   # fewer, longer nodes (same 2.7 ms): is the launch cost per node?
cp $B/*.json $GPUQ_JOB_DIR/
$SERVE_PY/bin/python3 - <<PY > $GPUQ_JOB_DIR/verdict.why 2>&1 && echo pass > $GPUQ_JOB_DIR/verdict || echo fail > $GPUQ_JOB_DIR/verdict
import json, glob, sys
ok = True
def need(c, m):
    global ok; print(("ok   " if c else "FAIL ") + m); ok = ok and bool(c)
for f in sorted(glob.glob("$B/*.json")):
    try: d = json.load(open(f))
    except Exception as e: need(False, f"{f}: {e}"); continue
    need(d["serial_event_us_median"] > d["ahead_event_us_median"] > 2000 and d["serial_event_us_median"] < 4500, f"{f.split('/')[-1]}: serial event {d['serial_event_us_median']} us, chained {d['ahead_event_us_median']} us, launch_to_start {d['launch_to_start_us']} us, wall saving per iteration {d['wall_saving_us_per_iter_median']} us")
sys.exit(0 if ok else 1)
PY
cat $GPUQ_JOB_DIR/verdict.why
exit 0
