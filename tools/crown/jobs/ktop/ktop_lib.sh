# CROWN KTOP-NORM evaluation library (sourced by job_crown_ktop_{s1,s2,s3,dry}.sh on esnixi; copied to /var/lib/foxfire/crown/ktop/jobs/ with the python tools).
# Behavior-changing opt-in experiment (BASALT_QWEN4_KTOP=<r>, BASALT_QWEN4_KTOP_NORM=token_alpha): not a BF16 restoration, waives no CROWN protocol v1 criterion. Tier 1 discovery data only.
# One engine (basalt-crown-ktop), one pack (R0-dense-q8, --kv int8, --spec 0 native), arms differ by env only: K8 (KTOP unset, control), K12n, K16n. Evidence per arm is the engine's own
# lines: the `[server] ... kv= ... spec=` line and the `ktop: routed experts per token r= ...` line (aggregate.py armcheck): a mismatch is `line_mismatch`, never a pass.
# Existing tools reused unchanged: inkbench_d.py (coding slice), run_v2_agent.py + grade_toolcall_v3 (tools), lv05_ctxprobe.py (retrieval), spec_probe_crown.py (copy with --kv: speed, acceptance).
HERE=/var/lib/foxfire/crown/ktop/jobs
. $HERE/crown_ktop.env
. /var/lib/foxfire/crown/rc/jobs/crown_rc.env
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
unset BASALT_QWEN4_KTOP BASALT_QWEN4_KTOP_NORM
PYX=$SERVE_PY/bin/python3
R0Q8=/var/lib/foxfire/packs-candidates/crown-acc/R0-dense-q8.basalt
R0Q8_SHA=def0a9161a3766cfaf92e0ccdc69d4c8b02c78b4438d3c3912bc11ddde0389c8
R0DF=/var/lib/foxfire/packs-candidates/crown-final/R0-dense-q8-dflash2.basalt
R0DF_REC=/var/lib/foxfire/packs-candidates/crown-final/new.sha
R0MDF=/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt
REV=/var/lib/foxfire/revised
LV=/var/lib/foxfire/leviathan/lv05
LV_PROBE_SHA=ec2eaa323428527e6e3498fe63984b13f9bdce7863763a33606dce59d0f182e1
WORK=/root/integ/ink/work/work-qwen4.jsonl.gz
SLICE=$HERE/slice.json
O=/var/lib/foxfire/crown/ktop/run-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
# ---- hash gates: engine (new and control), pack, and the DFlash2 pack choice
hash_gates() {   # $1 = engine to run the arms on (KTOP_ENGINE or CROWN_ENGINE), $2 its sha256
  ARM_ENGINE=$1; ARM_ENGINE_SHA=$2
  local ge gc gp; ge=$(sha256sum $ARM_ENGINE/bin/basalt | cut -d" " -f1); gp=$(sha256sum $R0Q8 | cut -d" " -f1)
  if [ "$ge" != "$ARM_ENGINE_SHA" ] || [ "$gp" != "$R0Q8_SHA" ]; then echo "hash mismatch: engine $ge (want $ARM_ENGINE_SHA) pack $gp (want $R0Q8_SHA)" | tee $O/hash.txt; exit 2; fi
  { echo "engine $ARM_ENGINE bin/basalt sha256 $ge"; echo "pack $R0Q8 sha256 $gp"; } | tee $O/hash.txt
  if [ -n "$NEED_CTL" ]; then
    gc=$(sha256sum $CROWN_ENGINE/bin/basalt | cut -d" " -f1)
    [ "$gc" = "$CROWN_ENGINE_SHA256" ] || { echo "control hash mismatch $gc" | tee -a $O/hash.txt; exit 2; }
    echo "control $CROWN_ENGINE bin/basalt sha256 $gc" | tee -a $O/hash.txt
  fi
  DFP=""; DFL=""
  if [ -n "$NEED_DFLASH" ]; then
    if [ -f $R0DF ] && [ -f $R0DF_REC ]; then
      local want got; want=$(cut -d" " -f1 $R0DF_REC); got=$(sha256sum $R0DF | cut -d" " -f1)
      if [ "$want" = "$got" ]; then DFP=$R0DF; DFL="R0-dense-q8-dflash2 (graft record sha256 $got)"; else echo "R0-dense-q8-dflash2 sha $got != record $want: not used" | tee -a $O/hash.txt; fi
    fi
    if [ -z "$DFP" ] && [ -f $R0MDF ]; then DFP=$R0MDF; DFL="R0M-KV qwen4-radixark-nvfp4-text-dflash2 (a different pack: drafter-compatibility evidence only)"; fi
    echo "dflash2 pack: ${DFP:-none} ${DFL}" | tee -a $O/hash.txt
  fi
}
# ---- arm definitions
arm_env() {   # NAME -> ARM_R, ARM_ENV (env assignments), ARM_NORM
  case $1 in
    K8|K8ctl) ARM_R=0; ARM_NORM=null; ARM_ENV=();;
    K12n) ARM_R=12; ARM_NORM='"token_alpha"'; ARM_ENV=(BASALT_QWEN4_KTOP=12 BASALT_QWEN4_KTOP_NORM=token_alpha);;
    K16n) ARM_R=16; ARM_NORM='"token_alpha"'; ARM_ENV=(BASALT_QWEN4_KTOP=16 BASALT_QWEN4_KTOP_NORM=token_alpha);;
    *) echo "unknown arm $1" >&2; exit 2;;
  esac
}
mkarm() {   # NAME ENGINE ENGINE_SHA   (writes $O/NAME/arm.json, sets ARM_DIR and the arm's env)
  arm_env $1; ARM_NAME=$1; ARM_ENGINE=$2; ARM_DIR=$O/$1; mkdir -p $ARM_DIR
  printf '{"name":"%s","r":%s,"norm":%s,"kv":"int8","spec":"0","engine":"%s","engine_sha256":"%s","pack":"%s","pack_sha256":"%s","dflash_pack":"%s","dflash_label":"%s","repair_attempts":%s,"env":"%s"}\n' \
    $1 $ARM_R "$ARM_NORM" $2 $3 $R0Q8 $R0Q8_SHA "$DFP" "$DFL" "${KTOP_REPAIR:-0}" "${ARM_ENV[*]}" > $ARM_DIR/arm.json
}
armcheck() {   # DIR [extra args of aggregate.py armcheck] -> writes DIR/arm.verdict (`ok` or `line_mismatch: ...`); never overwritten by a later pass
  local d=$1; shift
  $PYX $HERE/aggregate.py armcheck $d $ARM_R "$@" > $d/arm.verdict 2>&1 || true
  echo "  $ARM_NAME $(basename $d): $(cat $d/arm.verdict)"
}
smi_start() { ( while true; do nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i 0 >> $1; sleep 2; done ) & SMI=$!; }
smi_stop() { kill $SMI 2>/dev/null; wait $SMI 2>/dev/null; }
envargs() { local e; for e in "${ARM_ENV[@]}"; do printf -- '--env\n%s\n' "$e"; done; }
# ---- parts (each one writes its own arm.verdict from the engine's lines)
part_probe() {   # boot, banner, finite logprobs, repeats equal (2 requests per kind, greedy), ktop line
  local d=$ARM_DIR/probe; mkdir -p $d
  local ea=(); local e; for e in "${ARM_ENV[@]}"; do ea+=(--env $e); done
  $PYX $HERE/ktop_probe.py probe --engine $ARM_ENGINE --serve-py $SERVE_PY --pack $R0Q8 --prof $PROF --out $d --kv int8 --spec 0 --repeat 2 "${ea[@]}" > $d/probe.out 2>&1 || true
  armcheck $d
}
part_speed() {   # native single-stream and six-worker aggregate tok/s, ledger workspace, peak VRAM (nvidia-smi while the arm ran)
  local d=$ARM_DIR/speed; mkdir -p $d; : > $d/vram_peak.txt
  smi_start $d/vram_peak.txt
  env "${ARM_ENV[@]}" $PYX $HERE/ktop_spec_probe.py --engine $ARM_ENGINE --serve-py $SERVE_PY --pack $R0Q8 --prof $PROF --out $d --modes spec0 --kv int8 \
    --kinds text,code --conc 1,6 --nreq 12 > $d/probe.out 2>&1 || true
  smi_stop
  nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader > $d/vram_after.txt
  armcheck $d/spec0 --kv int8 --spec 0; cp $d/spec0/arm.verdict $d/arm.verdict
}
part_dflash() {   # DFlash2 acceptance (accepted drafts and committed tokens per window) at depth 8 on the DFlash2 pack, same env
  [ -n "$DFP" ] || { echo "no dflash2 pack" > $ARM_DIR/dflash.skipped; return; }
  local d=$ARM_DIR/dflash; mkdir -p $d
  env "${ARM_ENV[@]}" $PYX $HERE/ktop_spec_probe.py --engine $ARM_ENGINE --serve-py $SERVE_PY --pack $DFP --prof $PROF --out $d --modes dflash8 --kv int8 \
    --kinds text,code,json --conc 1,6 --nreq 12 > $d/probe.out 2>&1 || true
  armcheck $d/dflash8 --kv int8 --spec 8 --drafter dflash2; cp $d/dflash8/arm.verdict $d/arm.verdict
}
part_coding() {   # IDS_JSON_EXPR: the slice's coding ids (or the dry-run subset) through inkbench_d.py, six workers, one pass
  local d=$ARM_DIR/coding; rm -rf $d; mkdir -p $d $d/home
  $PYX -c 'import json,sys; ids=sys.argv[3].split() or json.load(open(sys.argv[1]))["coding"]["ids"]; json.dump({"order": ids, "subset_every_3rd": [], "n": len(ids)}, open(sys.argv[2],"w"))' $SLICE $d/plan.json "$CODING_IDS"
  ( . /root/integ/tools/integrated/env.sh; export HOME=$d/home XDG_CACHE_HOME=$d/home/.cache; cd /root/integ
    env "${ARM_ENV[@]}" $PY /root/integ/tools/integrated/inkcmp/inkbench_d.py --arm $ARM_NAME --out $d --work $WORK --plan $d/plan.json --passes 6:full --deadline-full 5400 \
      --boot-engine $ARM_ENGINE --pack $R0Q8 --spec 0 --drafter none "--server-extra=--kv int8" > $d/inkbench.out 2>&1 < /dev/null ) ; local rc=$?
  nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader > $d/vram_after.txt
  local want; want=$($PYX -c 'import json,sys; print(json.load(open(sys.argv[1]))["n"])' $d/plan.json); local got=0; [ -f $d/L6-full/responses.jsonl ] && got=$(wc -l < $d/L6-full/responses.jsonl)
  armcheck $d --kv int8 --spec 0
  if [ $rc != 0 ] || [ "$got" != "$want" ]; then echo "boot_failed_or_incomplete rc=$rc lines=$got of $want; $(cat $d/arm.verdict)" > $d/arm.verdict; tail -5 $d/inkbench.out > $d/fail_tail.txt; fi
}
part_tool() {   # TOOL_IDS REPS: run_v2_agent.py (Gate v2 harness, unchanged; only v2_engine.py's KV_PACK = R0-dense-q8, as job_cr06_fact_tool.sh), rows graded later by grade_toolcall_v3 raw + filtered
  local ids=$1 reps=$2 d=$ARM_DIR/tool; rm -rf $d; mkdir -p $d/corpus/toolcall; local t
  for t in $ids; do ln -s $REV/corpus/toolcall/$t.json $d/corpus/toolcall/$t.json; done
  rm -rf $d/scripts; cp -r $REV/scripts $d/scripts
  sed -i -E "s|^KV_PACK = .*\$|KV_PACK = \"$R0Q8\"|" $d/scripts/v2_engine.py; diff $REV/scripts/v2_engine.py $d/scripts/v2_engine.py > $d/v2_engine.diff
  cmp $REV/scripts/run_v2_agent.py $d/scripts/run_v2_agent.py || { echo "run_v2_agent.py differs" > $d/arm.verdict; return; }
  ( cd $d; while true; do pgrep -af "bin/basalt --serve" >> $d/argv.raw; sleep 4; done ) & local poll=$!
  local rep rc=0
  for rep in $(seq 1 $reps); do
    ( cd $d; env "${ARM_ENV[@]}" python3 scripts/run_v2_agent.py tool --tag KV --rep $rep --out $d --engine $ARM_ENGINE --kv int8 --corpus $d/corpus > $d/run-rep$rep.log 2>&1 ) || rc=1
  done
  kill $poll 2>/dev/null; sort -u $d/argv.raw > $d/argv.txt 2>/dev/null
  armcheck $d --no-banner
  local n=0 want=$(echo $ids | wc -w); for rep in $(seq 1 $reps); do [ -f $d/tool-KV-rep$rep.jsonl ] && [ "$(wc -l < $d/tool-KV-rep$rep.jsonl)" = "$want" ] && n=$((n + 1)); done
  grep -q -- "--model $R0Q8" $d/argv.txt && grep -q -- "--kv int8 " $d/argv.txt || echo "argv_mismatch: engine command line lacks the pack or --kv int8 ($(head -c 200 $d/argv.txt))" > $d/arm.verdict
  if [ $rc != 0 ] || [ $n != $reps ]; then echo "incomplete rc=$rc reps_with_all_rows=$n of $reps; $(cat $d/arm.verdict)" > $d/arm.verdict; fi
}
part_ret() {   # SEEDS: 32K reasoning-enabled retrieval, E4 settings (decoys 4, reasoning low, 6000 tokens, target 25500), seeds from 2000 (the E4 arm's seeds)
  local seeds=$1 d=$ARM_DIR/ret; rm -rf $d; mkdir -p $d
  env "${ARM_ENV[@]}" $PYX $LV/tools/lv05_ctxprobe.py run --engine $ARM_ENGINE --serve-py $SERVE_PY --pack $R0Q8 --decoys 4 --arm "cand=--kv int8" --reasoning low --max-tokens 6000 \
    --out $d/32768 --ctx 32768 --seeds $seeds --target 25500 --seed-start 2000 > $d/run.log 2>&1 || true
  armcheck $d --kv int8 --spec 0
  [ -f $d/32768/cand/result.json ] || echo "incomplete: no result.json; $(cat $d/arm.verdict)" > $d/arm.verdict
}
ret_selftest() {   # the probe's own grader must pass its selftest, and the probe is the pinned one
  [ "$(sha256sum $LV/tools/lv05_ctxprobe.py | cut -d" " -f1)" = $LV_PROBE_SHA ] || { echo "lv05_ctxprobe.py hash differs" | tee -a $O/hash.txt; exit 2; }
  $PYX $LV/tools/lv05_ctxprobe.py selftest > $O/ret_selftest.txt 2>&1 || { echo "lv05_ctxprobe selftest failed" | tee -a $O/hash.txt; exit 2; }
}
finish() {   # STAGE [arms]: aggregate and write the verdict from measured fields; the gate decisions are made by gate.py, never here
  local stage=$1 arms=$2
  $PYX $HERE/aggregate.py $O --out $O/results.json --slice $SLICE > $O/aggregate.out 2>&1 || cat $O/aggregate.out
  local v; v=$($PYX $HERE/aggregate.py verdict $O/results.json --stage $stage ${arms:+--arms $arms})
  echo "$v" > $O/verdict.detail; head -1 $O/verdict.detail > $GPUQ_JOB_DIR/verdict; cat $O/verdict.detail
  cp $O/results.json $O/hash.txt $O/verdict.detail $GPUQ_JOB_DIR/ 2>/dev/null
  echo "job verdict: $(cat $GPUQ_JOB_DIR/verdict) (run dir $O)"
}
