# CROWN step 3 tuning sweep (gpuq job on esnixi). Engine: basalt-crown-rc (crown_rc.env CROWN_ENGINE, sha256 gate), pack R0-dense-q8 (sha256 gate), --kv nvfp4 (the only profile with hot cells / BASIN), drafter mtp.
# One variable at a time around the untuned arm. A wrapper sets:
#   TUNE_NAME   short name of this job's part (width, conc, prefill, hot, final ...)
#   TUNE_CORPUS arms for the 185-task corpus, one per line:  name|spec|server-extra flags|env assignments
#   TUNE_MT     arms for mtbench (22 tasks), one per line:   name|spec|server args replacing the defaults of the mtbench base line (see MT_BASE)|env assignments
# Corpus arm: tools/integrated/inkcmp/inkbench_d.py, six workers, 185 requests (the AS-01 L6 pass), as job_cr-t2-dq8.sh. The arm is complete when responses.jsonl has 185 lines;
# the validated count is graded afterwards on the Mac (tools/crown/t2_taskdiff.py), the same grader as CR02. Evidence per arm: the server's own "[server] ... kv= prefill= drafter= max-running= spec=" line
# is copied to arm.txt and compared with the arm's flags by the job; a boot that fails (for example OOM) is recorded as "boot_failed" with the log tail, not retried here.
# Job verdict: pass when every arm completed and its server line matched its flags; partial when some arm did not boot or complete (recorded); fail when the untuned arm failed or the hash gate fails.
HERE=/var/lib/foxfire/crown/rc/jobs
. $HERE/crown_rc.env
. /root/integ/tools/integrated/env.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
ENG=$CROWN_ENGINE
PACK=/var/lib/foxfire/packs-candidates/crown-acc/R0-dense-q8.basalt
PACK_SHA=def0a9161a3766cfaf92e0ccdc69d4c8b02c78b4438d3c3912bc11ddde0389c8
V24=/var/lib/foxfire/crown/rc/tune/24k.bin
M=/var/lib/foxfire/crown/mtbench
PROF=/nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2/data/profiles/qwen4exp-40x256.prof
MTSERVE=/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env
O=/var/lib/foxfire/crown/rc/tune/run-$(basename $GPUQ_JOB_DIR); mkdir -p $O/corpus $O/mt
echo fail > $GPUQ_JOB_DIR/verdict
got=$(sha256sum $ENG/bin/basalt | cut -d" " -f1); gp=$(sha256sum $PACK | cut -d" " -f1)
if [ "$got" != "$CROWN_ENGINE_SHA256" ] || [ "$gp" != "$PACK_SHA" ]; then echo "hash mismatch: engine $got pack $gp" | tee $O/hash.txt; exit 2; fi
echo "engine $ENG sha256 $got; pack $PACK sha256 $gp; job $GPUQ_JOB_DIR; part $TUNE_NAME" | tee $O/hash.txt
[ -f $V24 ] || { mkdir -p $(dirname $V24); $PY $HERE/draft_vocab_bin.py $HERE/basalt-tree/data/draft-vocab/qwen4-mtp-24k.txt $V24; }
sha256sum $V24 >> $O/hash.txt
# want: key=value fragments of the server line the arm must show
line_ok() {   # server line, spec, flags -> 0 when the line carries them (kv-resident, prefill, max-running are echoed by the server only when given)
  local l=$1 spec=$2 extra=$3
  [[ "$l" == *"spec=$spec "* ]] || return 1
  [[ "$l" == *"drafter=mtp"* ]] || return 1
  [[ "$l" == *"kv=nvfp4"* ]] || return 1
  local f; for f in max-running prefill kv-resident; do
    if [[ "$extra" =~ --$f\ ([0-9]+) ]]; then [[ "$l" == *"$f=${BASH_REMATCH[1]} "* ]] || return 1; fi
  done
  return 0
}
check_line() {   # armdir spec "extra"
  local d=$1 spec=$2 extra=$3 l; l=$(grep -h -m1 "drafter=" $d/server.stdout $d/server.out 2>/dev/null | head -1)
  echo "$l" > $d/arm.txt
  line_ok "$l" "$spec" "$extra" || return 1
  if [[ "$extra" == *"--draft-vocab"* ]]; then grep -q -E "draft (vocabulary: 24000 tokens|head over 24000 listed)" $d/server.stdout $d/server.out $d/home/.cache/basalt/*/engine.log $d/engine.log 2>/dev/null || return 1; fi
  return 0
}
status=pass; base_ok=1
run_corpus() {   # name spec extra envs
  local n=$1 spec=$2 extra=${3//@V24@/$V24} envs=$4 d=$O/corpus/$1 rc
  rm -rf $d; mkdir -p $d; cd /root/integ
  env $envs $PY /root/integ/tools/integrated/inkcmp/inkbench_d.py --arm $n --out $d --work /root/integ/ink/work/work-qwen4.jsonl.gz --plan /root/integ/ink/work/plan.json --passes 6:full \
    --boot-engine $ENG --pack $PACK --spec $spec --drafter mtp --server-extra "$extra" > $d/inkbench.out 2>&1 < /dev/null; rc=$?
  local lines=0; [ -f $d/L6-full/responses.jsonl ] && lines=$(wc -l < $d/L6-full/responses.jsonl)
  echo "$spec|$extra|$envs" > $d/flags.txt
  nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader > $d/vram_after.txt
  if [ $rc = 0 ] && [ "$lines" = 185 ]; then
    if check_line $d $spec "$extra"; then echo ok > $d/arm.verdict; else echo "line_mismatch" > $d/arm.verdict; status=partial; fi
  else
    echo "boot_failed_or_incomplete rc=$rc lines=$lines" > $d/arm.verdict; tail -5 $d/inkbench.out > $d/fail_tail.txt; status=partial
    [ "$n" = base ] && base_ok=0
  fi
  echo "corpus $n: $(cat $d/arm.verdict) wall $(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("wall_s"))' $d/L6-full/pass.json 2>/dev/null)"
}
MT_BASE="--max-context 262144 --max-running 2 --kv nvfp4 --greedy --gpu 0 --vram-reserve-mib 1024 --eos-ids 248046,248044 --prefill 16384 --kv-resident 40960 --prompt-cache 2 --conversation-cache-mib 8192 --kv-ram-pool-mib 24576"
run_mt() {   # name spec "flags that replace/extend" envs
  local n=$1 spec=$2 extra=${3//@V24@/$V24} envs=$4 d=$O/mt/$1 args rc; local extra0=$extra
  rm -rf $d; mkdir -p $d
  args="$MT_BASE"
  # replace the values of flags the arm names
  for f in --max-running --prefill --kv-resident; do
    if [[ "$extra" =~ $f\ ([0-9]+) ]]; then args=$(echo "$args" | sed -E "s/$f [0-9]+/$f ${BASH_REMATCH[1]}/"); extra=$(echo "$extra" | sed -E "s/$f [0-9]+//"); fi
  done
  args="$args --drafter mtp --spec $spec $extra"
  local envargs=(--env BASALT_QWEN4_BASIN_STATS=1 --env BASALT_QWEN4_BASIN_FORCE_TIER=1); local e; for e in $envs; do envargs+=(--env $e); done
  $MTSERVE/bin/python3 $M/tools/runner.py --engine $ENG --expect-engine-sha $CROWN_ENGINE_SHA256 --pack $PACK --serve-py $MTSERVE --prof $PROF --out $d \
    --seed 1212 --label crown-rc-$n --port 18092 "${envargs[@]}" --server-args "$args" > $d/runner.out 2>&1 < /dev/null; rc=$?
  echo "$args" > $d/flags.txt
  local v; v=$($MTSERVE/bin/python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("verdict"))' $d/result.json 2>/dev/null)
  local l; l=$(grep -h -m1 "drafter=" $d/server.out 2>/dev/null | head -1); echo "$l" > $d/arm.txt
  if [ $rc = 0 ] && [ "$v" = pass ] && line_ok "$l" "$spec" "$extra0" && { [[ "$extra0" != *"--draft-vocab"* ]] || grep -q -E "draft (vocabulary: 24000 tokens|head over 24000 listed)" $d/server.out $d/home/.cache/basalt/*/engine.log 2>/dev/null; }; then echo ok > $d/arm.verdict; else echo "failed rc=$rc verdict=$v" > $d/arm.verdict; tail -5 $d/runner.out > $d/fail_tail.txt; status=partial; [ "$n" = base ] && base_ok=0; fi
  echo "mt $n: $(cat $d/arm.verdict) $($MTSERVE/bin/python3 -c 'import json,sys; m=json.load(open(sys.argv[1]))["metrics"]; print(m["validated_tasks"], m["validated_tasks_per_gpu_hour"], m["run_wall_s"])' $d/result.json 2>/dev/null)"
}
while IFS='|' read -r n spec extra envs; do [ -n "$n" ] && run_corpus "$n" "$spec" "$extra" "$envs"; done <<< "$TUNE_CORPUS"
while IFS='|' read -r n spec extra envs; do [ -n "$n" ] && run_mt "$n" "$spec" "$extra" "$envs"; done <<< "$TUNE_MT"
[ $base_ok = 0 ] && status=fail
echo $status > $GPUQ_JOB_DIR/verdict
echo "job verdict: $status"
exit 0
