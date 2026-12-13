# CROWN up3 FEAT-003 item 7 (gpuq job on esnixi): reproduce upstream issue #2429 (short bursts wait longer with the default prompt cache) on crown-rc.
# Engine = crown-rc (CROWN_ENGINE of $HERE/crown_ctl.env, sha256 gate), production env and flags of job_mtbench_crown.sh (NVFP4 KV, --kv-resident 40960,
# --kv-ram-pool-mib 24576, --spec 0); the two arms differ only in the prompt cache: default (--prompt-cache 2 --conversation-cache-mib 8192) vs --prompt-cache 0.
# Parts: burst runs A1 B1 A2 B2 (bursts 8,16,32 x 3 repeats each; 6 bursts per arm and size give the A/A spread), then the mtbench S1-S6 run per arm.
# Output $O: burst-<arm><n>/burst.json, mtbench-<arm>/result.json, decision.json (rule in short_burst.py). The job verdict is pass when the harness produced
# complete numbers for both arms (every request complete by identity_guard, engine line per request, no crash); the reproduction verdict is in decision.json.
HERE=/var/lib/foxfire/crown/up3/jobs
. $HERE/crown_ctl.env
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
B=$HERE/burst
PY=$SERVE_PY/bin/python3
O=/var/lib/foxfire/crown/up3/run-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
got=$(sha256sum $CROWN_ENGINE/bin/basalt | cut -d" " -f1)
[ "$got" = "$CROWN_ENGINE_SHA256" ] || { echo "engine hash mismatch: $got" | tee $O/hash.txt >&2; exit 2; }
echo "crown-rc $CROWN_ENGINE sha256 $got" > $O/hash.txt; sha256sum $KVP >> $O/hash.txt
COMMON="--max-context 262144 --max-running 2 --kv nvfp4 --greedy --gpu 0 --vram-reserve-mib 1024 --eos-ids 248046,248044 --prefill 16384 --kv-resident 40960 --kv-ram-pool-mib 24576 --spec 0"
CACHE_ON="--prompt-cache 2 --conversation-cache-mib 8192"
CACHE_OFF="--prompt-cache 0"
ENVS="--env BASALT_QWEN4_BASIN_STATS=1 --env BASALT_QWEN4_BASIN_FORCE_TIER=1"
BAD=0
for run in on1 off1 on2 off2; do
  case $run in on*) ARGS="$COMMON $CACHE_ON";; *) ARGS="$COMMON $CACHE_OFF";; esac
  $PY $B/short_burst.py run --engine $CROWN_ENGINE --pack $KVP --serve-py $SERVE_PY --prof $PROF --out $O/burst-$run --label $run --port 18093 \
    --server-args "$ARGS" $ENVS --sizes 8,16,32 --repeats 3 > $O/burst-$run.out 2>&1
  rc=$?; tail -12 $O/burst-$run.out
  [ $rc = 0 ] && [ "$($PY -c 'import json,sys; print(json.load(open(sys.argv[1])).get("verdict"))' $O/burst-$run/burst.json 2>/dev/null)" = pass ] || { echo "burst $run failed rc=$rc"; BAD=1; }
done
for arm in on off; do
  [ $arm = on ] && ARGS="$COMMON $CACHE_ON" || ARGS="$COMMON $CACHE_OFF"
  $PY $B/mtbench/runner.py --engine $CROWN_ENGINE --expect-engine-sha $CROWN_ENGINE_SHA256 --pack $KVP --serve-py $SERVE_PY --prof $PROF --out $O/mtbench-$arm \
    --seed 1212 --label crown-rc-cache-$arm --port 18094 $ENVS --server-args "$ARGS" > $O/mtbench-$arm.out 2>&1
  rc=$?; tail -3 $O/mtbench-$arm.out
  [ $rc = 0 ] && [ "$($PY -c 'import json,sys; print(json.load(open(sys.argv[1])).get("verdict"))' $O/mtbench-$arm/result.json 2>/dev/null)" = pass ] || { echo "mtbench $arm failed rc=$rc"; BAD=1; }
done
$PY $B/short_burst.py decide --default $O/burst-on1/burst.json $O/burst-on2/burst.json --off $O/burst-off1/burst.json $O/burst-off2/burst.json --out $O/decision.json | tee $O/decision.out
[ $? = 0 ] || BAD=1
$PY - $O <<'PYEOF'
import json, sys
o = sys.argv[1]
d = json.load(open(o + "/decision.json"))
for arm in ("on", "off"):
    try:
        m = json.load(open(f"{o}/mtbench-{arm}/result.json"))["metrics"]
        d.setdefault("mtbench", {})[arm] = {k: m[k] for k in ("validated_tasks", "tasks", "validated_tasks_per_gpu_hour", "run_wall_s", "ttft_s", "prompt_tokens", "reused_tokens", "read_tokens", "avoided_prefill_pct", "decode_tok_s")}
    except Exception as e:
        d.setdefault("mtbench", {})[arm] = {"error": repr(e)}
json.dump(d, open(o + "/decision.json", "w"), indent=1, sort_keys=True)
PYEOF
echo "reproduces: $($PY -c 'import json,sys; print(json.load(open(sys.argv[1]))["reproduces"])' $O/decision.json)"
[ $BAD = 0 ] && echo pass > $GPUQ_JOB_DIR/verdict || echo fail > $GPUQ_JOB_DIR/verdict
echo "job verdict: $(cat $GPUQ_JOB_DIR/verdict)"
exit 0
