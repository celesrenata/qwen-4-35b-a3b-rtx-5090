# CROWN multi-turn productivity benchmark (mtbench), crown-mem engine with prefix reuse (gpuq job on esnixi).
# Engine, hash, flags and env are the CR-08 workload's (docs/crown/CR08_PREFIX_REUSE.md on branch crown-mem; prefix_bench.py mode on_pool_on):
# engine ni50hbaq... sha256 1f210cba..., --prompt-cache 2 --conversation-cache-mib 8192 --kv-ram-pool-mib 24576 --kv-resident 40960 --spec 0.
# CROWN_ENV may name another env file (crown-final.env pins the final engine 3d0d664d); the hash gate reads that file's pair.
HERE=/var/lib/foxfire/crown/mem/jobs
. ${CROWN_ENV:-$HERE/crown.env}
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
M=/var/lib/foxfire/crown/mtbench
OUT=$M/runs/${TAG:-crown}/$(basename $GPUQ_JOB_DIR); mkdir -p $OUT
echo fail > $GPUQ_JOB_DIR/verdict
got=$(sha256sum $CROWN_ENGINE/bin/basalt | cut -d" " -f1)
[ "$got" = "$CROWN_ENGINE_SHA256" ] || { echo "engine hash mismatch: $got" | tee $OUT/hash.txt >&2; exit 2; }
echo "engine $CROWN_ENGINE sha256 $got" > $OUT/hash.txt
$SERVE_PY/bin/python3 $M/tools/runner.py --engine $CROWN_ENGINE --expect-engine-sha $CROWN_ENGINE_SHA256 --pack $KVP --serve-py $SERVE_PY --prof $PROF --out $OUT \
  --seed ${SEED:-1212} --label crown-mem --port ${PORT:-18092} \
  --env BASALT_QWEN4_BASIN_STATS=1 --env BASALT_QWEN4_BASIN_FORCE_TIER=1 \
  --server-args "--max-context 262144 --max-running 2 --kv nvfp4 --greedy --gpu 0 --vram-reserve-mib 1024 --eos-ids 248046,248044 --prefill 16384 --kv-resident 40960 --prompt-cache 2 --conversation-cache-mib 8192 --kv-ram-pool-mib 24576 --spec 0" > $OUT/runner.out 2>&1
rc=$?
tail -3 $OUT/runner.out
sha256sum $KVP > $OUT/pack.sha256; echo $CROWN_ENGINE > $OUT/engine.path
nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader >> $OUT/vram_after.txt
if [ $rc = 0 ] && [ "$($SERVE_PY/bin/python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("verdict"))' $OUT/result.json 2>/dev/null)" = pass ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
echo "job verdict: $(cat $GPUQ_JOB_DIR/verdict)"
exit 0
