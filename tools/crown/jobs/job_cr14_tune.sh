# CR-14 bounded tuning of the selected default F (engine c072w, pack R0M-KV, dflash2 spec 8, nvfp4, max-running 6): one variable at a time (gpuq job on esnixi).
# Wrapper sets TUNE_NAME, TUNE_CORPUS (lines name|spec|server-extra flags|env), TUNE_MT (lines name|spec|server args that replace the mtbench control line|env).
# Corpus arm: inkbench_d.py as oc-c072w-D8 (185 requests, six workers). mtbench arm: tools/crown/mtbench/runner.py as job_mtbench_control.sh.
# An arm counts when it booted, completed, and the server's own "[server] ... drafter= max-running= spec=" line equals the arm's flags (checked here, not assumed);
# prefill / kv-resident / prompt-cache are checked in the cmd the engine was started with, and recorded when the engine echoes them. A boot failure (e.g. OOM) is recorded, not retried.
# Job verdict: pass when every arm completed with matching evidence, partial when some arm failed or did not match, fail when the engine hash gate fails.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
. /root/integ/tools/integrated/env.sh
export BASALT_QWEN4_PROMPT_WHOLE=1
ENG=/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2
ENG_SHA=9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5
M=/var/lib/foxfire/crown/mtbench
MTSERVE=/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env
O=/var/lib/foxfire/crown/cr14/tune/run-$(basename $GPUQ_JOB_DIR); mkdir -p $O/corpus $O/mt
echo fail > $GPUQ_JOB_DIR/verdict
got=$(sha256sum $ENG/bin/basalt | cut -d" " -f1); gp=$(sha256sum $KVP | cut -d" " -f1)
if [ "$got" != "$ENG_SHA" ] || [ "$gp" != "$KV_SHA256" ]; then echo "hash mismatch: engine $got pack $gp" | tee $O/hash.txt; exit 2; fi
echo "engine $ENG sha256 $got; pack $KVP sha256 $gp; job $GPUQ_JOB_DIR; part $TUNE_NAME" | tee $O/hash.txt
status=pass
# server line must carry spec= and max-running= of the arm; flags the arm names must be in the cmd the engine was started with
check_arm() {   # dir spec "extra" kind(c|m)
  local d=$1 spec=$2 extra=$3 l f cmd
  l=$(grep -h -m1 "drafter=" $d/server.stdout $d/server.out 2>/dev/null | head -1); echo "$l" > $d/arm.txt
  [[ "$l" == *"spec=$spec "* || "$l" == *"spec=$spec" ]] || return 1
  [[ "$l" == *"drafter=dflash2"* || "$spec" = 0 ]] || return 1
  if [[ "$extra" =~ --max-running\ ([0-9]+) ]]; then [[ "$l" == *"max-running=${BASH_REMATCH[1]}"* ]] || return 1; fi
  cmd=$(cat $d/cmd.json $d/cmd.txt $d/result.json 2>/dev/null | tr -d '",[]\n' | tr -s ' ')
  for f in prefill kv-resident prompt-cache conversation-cache-mib; do
    if [[ "$extra" =~ --$f\ ([0-9]+) ]]; then [[ "$cmd" == *"--$f ${BASH_REMATCH[1]}"* ]] || return 1; echo "$f ${BASH_REMATCH[1]} echoed_in_line=$([[ "$l" == *"$f=${BASH_REMATCH[1]}"* ]] && echo yes || echo no)" >> $d/arm.txt; fi
  done
  return 0
}
run_corpus() {   # name spec extra envs
  local n=$1 spec=$2 extra=$3 envs=$4 d=$O/corpus/$1 rc lines=0
  rm -rf $d; mkdir -p $d; cd /root/integ
  env $envs $PY /root/integ/tools/integrated/inkcmp/inkbench_d.py --arm $n --out $d --work /root/integ/ink/work/work-qwen4.jsonl.gz --plan /root/integ/ink/work/plan.json --passes 6:full \
    --boot-engine $ENG --pack $KVP --spec $spec --drafter dflash2 --server-extra "$extra" > $d/inkbench.out 2>&1 < /dev/null; rc=$?
  [ -f $d/L6-full/responses.jsonl ] && lines=$(wc -l < $d/L6-full/responses.jsonl)
  echo "$spec|$extra|$envs" > $d/flags.txt
  nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader > $d/vram_after.txt
  if [ $rc = 0 ] && [ "$lines" = 185 ]; then
    if check_arm $d $spec "$extra"; then echo ok > $d/arm.verdict; else echo line_mismatch > $d/arm.verdict; status=partial; fi
  else echo "boot_failed_or_incomplete rc=$rc lines=$lines" > $d/arm.verdict; tail -5 $d/inkbench.out > $d/fail_tail.txt; status=partial; fi
  echo "corpus $n: $(cat $d/arm.verdict) wall $($PY -c 'import json,sys;print(json.load(open(sys.argv[1])).get("wall_s"))' $d/L6-full/pass.json 2>/dev/null)"
}
MT_BASE="--max-context 149504 --max-running 6 --drafter dflash2 --kv nvfp4 --greedy --gpu 0 --vram-reserve-mib 1024"
run_mt() {   # name spec extra envs
  local n=$1 spec=$2 extra=$3 envs=$4 d=$O/mt/$1 args rc v e; local envargs=()
  rm -rf $d; mkdir -p $d
  args="$MT_BASE"
  for f in --max-running; do
    if [[ "$extra" =~ $f\ ([0-9]+) ]]; then args=$(echo "$args" | sed -E "s/$f [0-9]+/$f ${BASH_REMATCH[1]}/"); extra=$(echo "$extra" | sed -E "s/$f [0-9]+//"); fi
  done
  args="$args --spec $spec $extra"
  for e in $envs; do envargs+=(--env $e); done
  $MTSERVE/bin/python3 $M/tools/runner.py --engine $ENG --expect-engine-sha $ENG_SHA --pack $KVP --serve-py $MTSERVE --out $d --seed 1212 --label cr14-$n --port 18092 "${envargs[@]}" \
    --server-args "$args" > $d/runner.out 2>&1 < /dev/null; rc=$?
  echo "$args" > $d/flags.txt
  v=$($MTSERVE/bin/python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("verdict"))' $d/result.json 2>/dev/null)
  if [ $rc = 0 ] && [ "$v" = pass ] && check_arm $d $spec "$args"; then echo ok > $d/arm.verdict; else echo "failed rc=$rc verdict=$v" > $d/arm.verdict; tail -5 $d/runner.out > $d/fail_tail.txt; status=partial; fi
  echo "mt $n: $(cat $d/arm.verdict)"
}
while IFS='|' read -r n spec extra envs; do [ -n "$n" ] && run_corpus "$n" "$spec" "$extra" "$envs"; done <<< "$TUNE_CORPUS"
while IFS='|' read -r n spec extra envs; do [ -n "$n" ] && run_mt "$n" "$spec" "$extra" "$envs"; done <<< "${TUNE_MT:-}"
echo $status > $GPUQ_JOB_DIR/verdict
echo "job verdict: $status"
exit 0
