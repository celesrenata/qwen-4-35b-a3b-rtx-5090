# CROWN multi-turn productivity benchmark (mtbench), control engine: the deployed c072w with its deployed flags (gpuq job on esnixi).
# Amendment II section 2. The workload and graders are engine-neutral; only this script carries the engine configuration.
# Pattern: tools/overclock/jobs/job_oc-c072w-D8_r1.sh. The verdict is the runner's own result.json verdict (harness ran, engine lines found,
# no crash, grader self-check), not a task pass rate: the benchmark is a characterization.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1
M=/var/lib/foxfire/crown/mtbench
ENG=/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2
ENG_SHA=9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5
OUT=$M/runs/${TAG:-control}/$(basename $GPUQ_JOB_DIR); mkdir -p $OUT
echo fail > $GPUQ_JOB_DIR/verdict
got=$(sha256sum $ENG/bin/basalt | cut -d" " -f1)
[ "$got" = "$ENG_SHA" ] || { echo "engine hash differs: $got" | tee $OUT/hash.txt >&2; exit 2; }
echo "engine $ENG sha256 $got" > $OUT/hash.txt
$SERVE_PY/bin/python3 $M/tools/runner.py --engine $ENG --expect-engine-sha $ENG_SHA --pack $KVP --serve-py $SERVE_PY --out $OUT --seed ${SEED:-1212} \
  --label control-c072w --port ${PORT:-18091} \
  --server-args "--max-context 149504 --max-running 6 --spec 8 --drafter dflash2 --kv nvfp4 --greedy --gpu 0 --vram-reserve-mib 1024" > $OUT/runner.out 2>&1
rc=$?
tail -3 $OUT/runner.out
sha256sum $KVP > $OUT/pack.sha256; echo $ENG > $OUT/engine.path
nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader >> $OUT/vram_after.txt
if [ $rc = 0 ] && [ "$($SERVE_PY/bin/python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("verdict"))' $OUT/result.json 2>/dev/null)" = pass ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
echo "job verdict: $(cat $GPUQ_JOB_DIR/verdict)"
exit 0
