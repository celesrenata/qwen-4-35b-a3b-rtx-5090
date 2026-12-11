. /var/lib/foxfire/aftershock/jobs/a06/job_a06_common.sh
LV=/nix/store/61mv98yab8qbvscz1qsx6grfv3sxp75n-basalt-qwen4-lv02-0.7.2
chk $LV 6cb7dc36d0415708790672ad6c9f43eb119dbe739c2a9db190cd53e1f912b6e3
export $(arm_env Fbal)
L=/var/lib/foxfire/leviathan/lv02; mkdir -p $L; cp /var/lib/foxfire/leviathan/lv02_stats.py $L/ 2>/dev/null
ST=$SERVE_PY/bin/python3; TOOL=/var/lib/foxfire/leviathan/lv02_stats.py
SP=/var/lib/foxfire/overclock/spec_probe2.py
PD=/var/lib/foxfire/leviathan/lv02/lv02a-profile
D=$L/lv02b2-corpus; rm -rf $D; mkdir -p $D; J=$GPUQ_JOB_DIR
# the measured union table (rows -> distinct experts a layer) of the profile job's own windows
$ST $TOOL union-table $PD/stats-corpus.jsonl $PD/stats-probe.jsonl --out $D/union.txt > /dev/null 2>&1 || true
UN=$D/union.txt
probe() { # TAG ENGINE MODE STATS_FILE_OR_EMPTY [ENV=VAL ...]
  ( t=$1; e=$2; m=$3; s=$4; shift 4; for kv in "$@"; do export "$kv"; done
    [ -n "$s" ] && export BASALT_QWEN4_LV02_STATS=$s
    $ST $SP --engine $e --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $D/$t --modes $m \
      --kinds text,code,reasoning,json,tool --conc 1,2,4,6 --nreq 8 $EQC ) || true
}
SD=$L/lv02b2-screen
W=$(cat $SD/winner.txt 2>/dev/null)
if [ -z "$W" ]; then echo "FAIL: no winner.txt from the screen job" > $J/verdict.why; echo fail > $J/verdict; exit 0; fi
if [ "$W" = none ]; then echo "SKIPPED: the screen found no arm beyond noise, nothing was run (no measurement)" > $J/verdict.why; echo skipped > $J/verdict; exit 0; fi
. /root/integ/tools/integrated/env.sh
corpus() { # TAG ENGINE SPEC [ENV=VAL ...]
  ( t=$1; e=$2; sp=$3; shift 3; for kv in "$@"; do export "$kv"; done; cd /root/integ
    $PY /root/integ/tools/integrated/inkcmp/inkbench_d.py --arm lv02b-$t --out $D/$t --work /root/integ/ink/work/work-qwen4.jsonl.gz --plan /root/integ/ink/work/plan.json \
      --passes 6:full --boot-engine $e --pack $KVP --spec $sp --drafter dflash2 ) || true
}
case $W in
  C1) WS=8; set -- BASALT_EXP_DRAFT_COST=1;;
  S4) WS=4; set -- X=1;;
  S6) WS=6; set -- X=1;;
  A1) WS=8; set -- BASALT_QWEN4_LV02_ADAPT=1 BASALT_QWEN4_LV02_ADAPT_UNION=$UN;;
  *) echo "FAIL: unknown winner $W" > $J/verdict.why; echo fail > $J/verdict; exit 0;;
esac
for r in 1 2 3; do corpus ctl$r $E_F 8 X=1; corpus win$r $LV $WS "$@"; done
{
ok=1
echo "winner arm: $W"
$ST - <<PY || ok=0
import json, sys
good = True
for r in (1, 2, 3):
    row = []
    for t in ("ctl", "win"):
        p = json.load(open(f"$D/{t}{r}/L6-full/pass.json"))
        g = p["n_requests"] == 185 and p["n_ok"] == 185 and p["n_failed"] == 0 and p["n_timed_out"] == 0
        good = good and g
        row.append(f"{t}{r} {p['n_ok']}/{p['n_requests']} wall {p['wall_s']:.1f} s = {185 / p['wall_s'] * 3600:.0f} tasks/GPU-hour")
    print(("ok: " if good else "FAIL: ") + "; ".join(row))
sys.exit(0 if good else 1)
PY
echo ok=$ok
} >> $J/verdict.why 2>&1
grep -q "^ok=1" $J/verdict.why && echo pass > $J/verdict || echo fail > $J/verdict
exit 0
