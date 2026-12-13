# CROWN up3 validation (gpuq job on esnixi): basalt-crown-rc2 against basalt-crown-rc (control).
# Reads $HERE/crown_rc2.env (CROWN_ENGINE = rc2 + sha256, CROWN_CTL = crown-rc + sha256). Files in $HERE: cancel_probe.py, identity_guard.py, mem/ (crown-mem job scripts, basin_capacity.py).
# Parts (each writes $O/<part>.verdict; the job verdict is pass only when every part is pass):
#   hash    both engine hashes
#   cancel  #2436: tools/crown/cancel_probe.py on rc2 (native and dflash) and on crown-rc (native and dflash, recorded as the control, not graded for pass):
#           survivors decode while long prompts are abandoned mid-prefill with BASIN tiered KV and the expert cache loan active; graded from the engine's own log lines and responses
#   plan    #2415: the engine's own --gpu-plan JSON "spec" for --spec 2,4,6,7,8, prompt lookup on and off, rc2 vs crown-rc (a record, graded only for being produced by both engines)
#   cap     the 32x256K DFlash2 capacity probe (flags of gpuq 20261211-195932-crown-mem-r10-cap-d32x256k-dflash) on rc2 and crown-rc: predicted slots and shortfall as measured.
#           status infeasible_by_accounting is an expected, recorded outcome; the part fails only when an engine did not produce a result.json
HERE=/var/lib/foxfire/crown/up3/jobs
. $HERE/crown_rc2.env
STEPS=${CROWN_STEPS:-hash,cancel,plan,cap}
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
O=/var/lib/foxfire/crown/up3/validate-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
has() { [[ ,$STEPS, == *,$1,* ]]; }
skip() { echo skipped > $O/$1.verdict; echo "$1 skipped (STEPS=$STEPS)"; }
got=$(sha256sum $CROWN_ENGINE/bin/basalt | cut -d" " -f1); gotc=$(sha256sum $CROWN_CTL/bin/basalt | cut -d" " -f1)
if [ "$got" != "$CROWN_ENGINE_SHA256" ] || [ "$gotc" != "$CROWN_CTL_SHA256" ]; then echo "engine hash mismatch: rc2 $got crown-rc $gotc" | tee $O/hash.txt; exit 2; fi
echo "crown-rc2 $CROWN_ENGINE sha256 $got; crown-rc (control) $CROWN_CTL sha256 $gotc" | tee $O/hash.txt
echo pass > $O/hash.verdict
if has cancel; then
CV=pass
for arm in rc2:$CROWN_ENGINE ctl:$CROWN_CTL; do
  n=${arm%%:*}; e=${arm#*:}
  for mode in native dflash; do
    d=$O/cancel-$n-$mode
    $SERVE_PY/bin/python3 $HERE/cancel_probe.py --engine $e --serve-py $SERVE_PY --pack $KVP --prof $PROF --mode $mode --out $d > $d.out 2>&1
    echo "cancel $n $mode: $(grep -E '^VERDICT' $d.out)"; grep -E '^grader:|^\{' $d.out | head -8
    v=$(sed -n 's/^VERDICT //p' $d.out | head -1); echo "${v:-fail}" > $d.verdict
    [ "$n" = rc2 ] && [ "$v" != pass ] && CV=fail
  done
done
echo $CV > $O/cancel.verdict; echo "cancel verdict: $CV"
else skip cancel; fi
if has plan; then
PV=pass
for arm in rc2:$CROWN_ENGINE ctl:$CROWN_CTL; do
  n=${arm%%:*}; e=${arm#*:}; : > $O/plan-$n.txt
  for sd in 3 0; do for s in 2 4 6 7 8; do
    l=$(timeout 120 $e/bin/basalt --gpu-plan --model $KVP --spec $s --suffix-draft $sd --drafter dflash2 --max-context 262144 --max-running 32 --kv nvfp4 2>/dev/null | tail -1)
    echo "suffix-draft $sd spec $s $(echo "$l" | sed -n 's/.*"spec":\([0-9]*\).*/plan_spec=\1/p')" | tee -a $O/plan-$n.txt
    case "$l" in *'"spec":'*) ;; *) PV=fail;; esac
  done; done
done
echo $PV > $O/plan.verdict; echo "plan verdict: $PV"; diff $O/plan-ctl.txt $O/plan-rc2.txt > $O/plan.diff; cat $O/plan.diff
else skip plan; fi
if has cap; then
CAPV=pass
for arm in rc2:crown_rc2.env ctl:crown_ctl.env; do
  n=${arm%%:*}; envf=$HERE/${arm#*:}
  [ $n = ctl ] && printf 'CROWN_ENGINE=%s\nCROWN_ENGINE_SHA256=%s\n' $CROWN_CTL $CROWN_CTL_SHA256 > $envf
  mkdir -p $O/cap-$n
  env GPUQ_JOB_DIR=$O/cap-$n CROWN_ENV=$envf NAME=up3-$n-d32x256k-dflash SPEC=dflash8 RES=20480 POOL=49152 SESS=32 CTX=262144 bash $HERE/mem/job_crown_mem_cap.sh > $O/cap-$n/stdout 2>&1
  grep -E "^attempt|job verdict" $O/cap-$n/stdout | cut -c1-400; v=$(cat $O/cap-$n/verdict 2>/dev/null || echo fail); echo "cap $n: $v"
  $SERVE_PY/bin/python3 - /var/lib/foxfire/crown/mem/cap/up3-$n-d32x256k-dflash-$(basename $O/cap-$n)/summary.json <<'PY' | tee $O/cap-$n/measured.txt
import json, sys
try: d = json.load(open(sys.argv[1]))
except Exception as ex: print("no summary:", ex); sys.exit(0)
for a in d["attempts"]:
    g = (a.get("why") or {}).get("gpu") or {}
    print("status", a["status"], "expert_slots_pred", g.get("expert_slots_pred"), "surplus_mib", g.get("surplus_mib"), "feasible", g.get("feasible"), "min_expert_slots", a.get("min_expert_slots"))
PY
  [ "$v" = pass ] || [ "$v" = infeasible ] || CAPV=fail
done
echo $CAPV > $O/cap.verdict; echo "cap verdict: $CAPV"
else skip cap; fi
R=pass; sum=""
for part in hash cancel plan cap; do
  v=$(cat $O/$part.verdict 2>/dev/null || echo fail); sum="$sum $part=$v"
  if [ "$v" = fail ]; then R=fail; elif [ "$v" != pass ] && [ "$R" = pass ]; then R=partial; fi
done
echo $R > $GPUQ_JOB_DIR/verdict
echo "job verdict: $R ($sum )"
exit 0
