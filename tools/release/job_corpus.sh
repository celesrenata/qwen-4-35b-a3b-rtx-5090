# FOXFIRE release corpus run (gpuq): the 185-task engineering corpus on the release engine with WORKERS closed-loop clients (6 = the historical harness setting, 16 = the
# release concurrency), graded later on the Mac with tools/crown/t2_taskdiff.py. Same driver, plan and work file as tools/phoenix/jobs/job_phx_run.sh (corpus case); only
# the worker count is a variable. Telemetry 1 Hz beside the run. Verdict pass when 185 responses exist and the engine's own server line shows spec=8 and the flags.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
. /root/integ/tools/integrated/env.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_PYTHON_VERSIONS=any
W=${WORKERS:-6}
O=/var/lib/foxfire/release/runs/$NAME-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
env | grep -E "^(BASALT|CUDA)_" | sort > $O/env.txt
got=$(sha256sum $ENG/bin/basalt | cut -d" " -f1); gp=$(sha256sum $KVP | cut -d" " -f1)
[ "$got" = "$ESHA" ] && [ "$gp" = "$KV_SHA256" ] || { echo "hash mismatch" | tee $O/hash.txt; exit 2; }
echo "engine $ENG sha256 $got; pack $KVP sha256 $gp; workers $W; extra $EXTRA" | tee $O/hash.txt
bash /var/lib/foxfire/phoenix/tools/telemetry.sh start $O
cd /root/integ
$PY /root/integ/tools/integrated/inkcmp/inkbench_d.py --arm $NAME --out $O --work /root/integ/ink/work/work-qwen4.jsonl.gz --plan /root/integ/ink/work/plan.json --passes $W:full \
  --boot-engine $ENG --pack $KVP --spec 8 --drafter dflash2 --server-extra "$EXTRA" > $O/inkbench.out 2>&1
sha256sum $KVP > $O/pack.sha256; echo $ENG > $O/engine.path; echo "$ESHA" > $O/engine.sha256
l=$(wc -l < $O/L$W-full/responses.jsonl 2>/dev/null || echo 0)
ln=$(grep -h -m1 "drafter=\|ctx=.*kv=" $O/server.stdout 2>/dev/null | head -1); echo "$ln" > $O/arm.txt
[ "$l" = 185 ] && [[ "$ln" == *"spec=8"* ]] && [[ "$ln" == *"indexer-fp8"* ]] && [[ "$ln" == *"max-running=16"* ]] && echo pass > $GPUQ_JOB_DIR/verdict
bash /var/lib/foxfire/phoenix/tools/telemetry.sh stop $O > /dev/null
echo "job verdict: $(cat $GPUQ_JOB_DIR/verdict)"
exit 0
