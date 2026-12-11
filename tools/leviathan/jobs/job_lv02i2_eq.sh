. /var/lib/foxfire/aftershock/jobs/a06/job_a06_common.sh
LV=/nix/store/xdvpjn8cijcmdrlsdr3w3xfzr54mzny7-basalt-qwen4-lv02-0.7.2
chk $LV 7f9e617fe298bebc2074845c61af9ea955c26479161c21b1c67d10f7854d382c
export $(arm_env Fbal)
L=/var/lib/foxfire/leviathan/lv02; mkdir -p $L; cp /var/lib/foxfire/leviathan/lv02_stats.py $L/ 2>/dev/null
ST=$SERVE_PY/bin/python3; TOOL=/var/lib/foxfire/leviathan/lv02_stats.py
SP=/var/lib/foxfire/overclock/spec_probe2.py
PD=/var/lib/foxfire/leviathan/lv02/lv02a2-profile
D=$L/lv02i2-eq; rm -rf $D; mkdir -p $D; J=$GPUQ_JOB_DIR
# the measured union table (rows -> distinct experts a layer) of the profile job's own windows
$ST $TOOL union-table $PD/stats-corpus.jsonl $PD/stats-probe.jsonl --out $D/union.txt > /dev/null 2>&1 || true
UN=$D/union.txt
probe() { # TAG ENGINE MODE STATS_FILE_OR_EMPTY [ENV=VAL ...]
  ( t=$1; e=$2; m=$3; s=$4; shift 4; for kv in "$@"; do export "$kv"; done
    [ -n "$s" ] && export BASALT_QWEN4_LV02_STATS=$s
    $ST $SP --engine $e --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $D/$t --modes $m \
      --kinds text,code,reasoning,json,tool --conc 1,2,4,6 --nreq 8 $EQC ) || true
}
EQC=--eq-conc=2,4,6
for r in 1 2; do
  probe ctl$r $E_F dflash8 ""
  probe a1_$r $LV dflash8 $D/stats-a1_$r.jsonl BASALT_QWEN4_LV02_ADAPT=1 BASALT_QWEN4_LV02_ADAPT_UNION=$UN
  probe c1_$r $LV dflash8 "" BASALT_EXP_DRAFT_COST=1
  probe cap$r $LV dflash8 "" BASALT_QWEN4_LV02_CAP=$D/cap$r BASALT_QWEN4_LV02_CAP_EVERY=50
done
{
ok=1; chkl() { "$@" && echo "ok: $*" || { echo "FAIL: $*"; ok=0; }; }
[ -s $UN ] && echo "ok: union table $(wc -l < $UN) points" || { echo "FAIL: no union table from $PD"; ok=0; }
for t in ctl1 a1_1 c1_1 ctl2 a1_2 c1_2; do [ -s $D/$t/probe.json ] || { echo "FAIL: no probe $t"; ok=0; }; done
chkl $ST $TOOL equal $D/ctl1/probe.json $D/a1_1/probe.json $D/ctl2/probe.json $D/a1_2/probe.json
chkl $ST $TOOL equal $D/ctl1/probe.json $D/c1_1/probe.json $D/c1_2/probe.json
chkl $ST $TOOL equal $D/ctl1/probe.json $D/cap1/probe.json $D/cap2/probe.json
chkl $ST $TOOL equal-conc --ctl $D/ctl1/probe.json $D/ctl2/probe.json --arm $D/cap1/probe.json $D/cap2/probe.json
# concurrency 2,4,6: fixed prompts sent together, graded where the control repeats agree
chkl $ST $TOOL equal-conc --ctl $D/ctl1/probe.json $D/ctl2/probe.json --arm $D/a1_1/probe.json $D/a1_2/probe.json
chkl $ST $TOOL equal-conc --ctl $D/ctl1/probe.json $D/ctl2/probe.json --arm $D/c1_1/probe.json $D/c1_2/probe.json
for r in 1 2; do chkl $ST $TOOL check $D/stats-a1_$r.jsonl --min-windows 300 --min-engine-frac 0.9 --min-conc 1 2 4 6; done
echo ok=$ok
} > $J/verdict.why 2>&1
grep -q "^ok=1" $J/verdict.why && echo pass > $J/verdict || echo fail > $J/verdict
exit 0
