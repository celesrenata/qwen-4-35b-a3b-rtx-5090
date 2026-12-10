. /var/lib/foxfire/aftershock/jobs/a06/job_a06_common.sh
# AS-06 capacity: six sessions x 262,136 tokens, peak VRAM, expert residency (min_expert_slots), sustained occupancy (exact + six decoding
# at once), pool waits. Each config is repeated (at most three attempts) until all six sessions are exact (the serve layer's own stop
# tokens can end one early); every attempt is kept. Arms: A (c072w, reserve 1024), Fbal (reserve 1024, FP32), Fmax (FP8, reserve 128),
# DFlash2 depth 8; Fmax also depth 4 and native.
# Verdict: pass when Fmax at depth 8 has an exact attempt with min_expert_slots 10240 and no pool waits; the other rows are measurements.
B=$A6/cap; rm -rf $B; mkdir -p $B
run() { # tag arm config
  for at in a1 a2 a3; do
    mkdir -p $B/$1/$at
    ( V="$(arm_env $2)"; [ -n "$V" ] && export $V
      $SERVE_PY/bin/python3 /var/lib/foxfire/ascend/capacity_exact.py --engine $(arm_engine $2) --serve-py $SERVE_PY --pack $KVP --prof $PROF \
        --out $B/$1/$at --configs $3 --gen 12000 --total 262136 --ctx 262144 ) || true
    $SERVE_PY/bin/python3 -c "import json,sys; d=json.load(open('$B/$1/$at/capacity_exact.json'))['configs']['$3']; sys.exit(0 if d.get('exact')==[True]*6 else 1)" 2>/dev/null && break
  done
}
run Fmax-d8 Fmax dflash8-fp8-p16384-t262136-r128
run Fmax-d4 Fmax dflash4-fp8-p16384-t262136-r128
run Fmax-n Fmax spec0-fp8-p16384-t262136-r128
run Fbal-d8 Fbal dflash8-fp32-p16384-t262136-r1024
run A-d8 A dflash8-fp32-p16384-t262136-r1024
$SERVE_PY/bin/python3 - <<'PY' > $GPUQ_JOB_DIR/verdict || echo fail > $GPUQ_JOB_DIR/verdict
import json, glob
B = "/var/lib/foxfire/aftershock/a06/cap"; summ = {}
for f in sorted(glob.glob(f"{B}/*/*/capacity_exact.json")):
    for cfg, v in json.load(open(f))["configs"].items():
        summ["/".join(f.split("/")[-3:-1])] = {x: v.get(x) for x in ("exact", "max_sessions_decoding_at_once", "min_expert_slots", "pool_waits", "overlap_window_s", "wall_s")} | {"peak_mib": (v.get("smi") or {}).get("peak_mib"), "cfg": cfg}
json.dump(summ, open(f"{B}/summary.json", "w"), indent=1)
good = lambda a: a["exact"] == [True] * 6 and a["max_sessions_decoding_at_once"] == 6 and a["min_expert_slots"] == 10240 and a["pool_waits"] == []
print("pass" if any(good(v) for k, v in summ.items() if k.startswith("Fmax-d8/")) else "fail")
PY
exit 0
