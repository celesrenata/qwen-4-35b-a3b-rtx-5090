# CROWN up3 FEAT-003 item 7 (gpuq job on esnixi): reproduce upstream issue #2429 (short bursts wait longer with the default prompt cache) on crown-rc.
# Engine = crown-rc (CROWN_ENGINE of $HERE/crown_ctl.env, sha256 gate), production env and flags of job_mtbench_crown.sh (NVFP4 KV, --kv-resident 40960,
# --kv-ram-pool-mib 24576, --spec 0); the two arms differ only in the prompt cache: default (--prompt-cache 2 --conversation-cache-mib 8192) vs --prompt-cache 0.
# Parts: per mode (spec0 production flags, dflash = batched DFlash2) burst runs A1 B1 A2 B2 (bursts 8,16,32 x 3 repeats each; 6 bursts per arm and size give the A/A spread), then the mtbench S1-S6 run per arm (spec0).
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
COMMON="--max-context 262144 --kv nvfp4 --greedy --gpu 0 --vram-reserve-mib 1024 --eos-ids 248046,248044 --prefill 16384 --kv-resident 40960 --kv-ram-pool-mib 24576"
# spec0 = the production flags of job_mtbench_crown.sh (--max-running 2 --spec 0); dflash = the issue's mode (batched DFlash2: --spec 8 --drafter dflash2, six slots)
MODE_spec0="--max-running 2 --spec 0"
MODE_dflash="--max-running 6 --spec 8 --drafter dflash2"
CACHE_ON="--prompt-cache 2 --conversation-cache-mib 8192"
CACHE_OFF="--prompt-cache 0"
ENVS="--env BASALT_QWEN4_BASIN_STATS=1 --env BASALT_QWEN4_BASIN_FORCE_TIER=1"
BAD=0
for mode in ${BURST_MODES:-spec0 dflash}; do
  eval MF=\$MODE_$mode
  for run in on1 off1 on2 off2; do
    case $run in on*) ARGS="$COMMON $MF $CACHE_ON";; *) ARGS="$COMMON $MF $CACHE_OFF";; esac
    $PY $B/short_burst.py run --engine $CROWN_ENGINE --pack $KVP --serve-py $SERVE_PY --prof $PROF --out $O/burst-$mode-$run --label $mode-$run --port 18093 \
      --server-args "$ARGS" $ENVS --sizes 8,16,32 --repeats 3 > $O/burst-$mode-$run.out 2>&1
    rc=$?; tail -12 $O/burst-$mode-$run.out
    [ $rc = 0 ] && [ "$($PY -c 'import json,sys; print(json.load(open(sys.argv[1])).get("verdict"))' $O/burst-$mode-$run/burst.json 2>/dev/null)" = pass ] || { echo "burst $mode $run failed rc=$rc"; BAD=1; }
  done
  $PY $B/short_burst.py decide --default $O/burst-$mode-on1/burst.json $O/burst-$mode-on2/burst.json --off $O/burst-$mode-off1/burst.json $O/burst-$mode-off2/burst.json --out $O/decision-$mode.json > $O/decision-$mode.out 2>&1
  [ $? = 0 ] || BAD=1
  cat $O/decision-$mode.out
done
for arm in on off; do
  [ $arm = on ] && ARGS="$COMMON $MODE_spec0 $CACHE_ON" || ARGS="$COMMON $MODE_spec0 $CACHE_OFF"
  $PY $B/mtbench/runner.py --engine $CROWN_ENGINE --expect-engine-sha $CROWN_ENGINE_SHA256 --pack $KVP --serve-py $SERVE_PY --prof $PROF --out $O/mtbench-$arm \
    --seed 1212 --label crown-rc-cache-$arm --port 18094 $ENVS --server-args "$ARGS" > $O/mtbench-$arm.out 2>&1
  rc=$?; tail -3 $O/mtbench-$arm.out
  [ $rc = 0 ] && [ "$($PY -c 'import json,sys; print(json.load(open(sys.argv[1])).get("verdict"))' $O/mtbench-$arm/result.json 2>/dev/null)" = pass ] || { echo "mtbench $arm failed rc=$rc"; BAD=1; }
done
$PY - $O <<'PYEOF'
import json, sys
o = sys.argv[1]
d = {"modes": {}}
for mode in ("spec0", "dflash"):
    try: d["modes"][mode] = json.load(open(f"{o}/decision-{mode}.json"))
    except Exception as e: d["modes"][mode] = {"error": repr(e)}
spec0 = d["modes"].get("spec0", {})
d["reproduces_production_env"] = bool(spec0.get("reproduces"))
d["reproduces_dflash"] = bool(d["modes"].get("dflash", {}).get("reproduces"))
d["reproduces"] = d["reproduces_production_env"] or d["reproduces_dflash"]
d["harness_complete"] = all(m.get("harness_complete") for m in d["modes"].values())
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
