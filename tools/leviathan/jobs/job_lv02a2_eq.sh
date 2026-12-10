. /var/lib/foxfire/aftershock/jobs/a06/job_a06_common.sh
LV=/nix/store/xdvpjn8cijcmdrlsdr3w3xfzr54mzny7-basalt-qwen4-lv02-0.7.2
chk $LV 7f9e617fe298bebc2074845c61af9ea955c26479161c21b1c67d10f7854d382c
export $(arm_env Fbal)
L=/var/lib/foxfire/leviathan/lv02; mkdir -p $L; cp /var/lib/foxfire/leviathan/lv02_stats.py $L/ 2>/dev/null
ST=$SERVE_PY/bin/python3; TOOL=/var/lib/foxfire/leviathan/lv02_stats.py
SP=/var/lib/foxfire/overclock/spec_probe2.py
probe() { # TAG ENGINE STATS_FILE_OR_EMPTY
  ( [ -n "$3" ] && export BASALT_QWEN4_LV02_STATS=$3; $ST $SP --engine $2 --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $D/$1 --modes dflash8 \
      --kinds text,code,reasoning,json,tool --conc 1,2,4,6 --nreq 8 ) || true
}
D=$L/lv02a2-eq; rm -rf $D; mkdir -p $D; J=$GPUQ_JOB_DIR
for r in 1 2; do probe ctl$r $E_F ""; probe off$r $LV ""; probe on$r $LV $D/stats-on$r.jsonl; done
{
ok=1; chkl() { "$@" && echo "ok: $*" || { echo "FAIL: $*"; ok=0; }; }
for t in ctl1 off1 on1 ctl2 off2 on2; do [ -s $D/$t/probe.json ] || { echo "FAIL: no probe $t"; ok=0; }; done
chkl $ST $TOOL equal $D/ctl1/probe.json $D/off1/probe.json $D/on1/probe.json $D/ctl2/probe.json $D/off2/probe.json $D/on2/probe.json
[ -e $D/off1/stats.jsonl ] && { echo "FAIL: stats written with the env unset"; ok=0; }
ls $D/*.jsonl 2>/dev/null | grep -qv stats-on && { echo "FAIL: a stats file from an unset run"; ok=0; }
for r in 1 2; do chkl $ST $TOOL check $D/stats-on$r.jsonl --min-windows 300 --min-engine-frac 0.9 --min-conc 1 2 4 6; done
$ST $TOOL summarize $D/stats-on1.jsonl $D/stats-on2.jsonl --json $D/summary.json > $D/summary.txt 2>&1 || ok=0
for r in 1 2; do $ST $TOOL overhead --off $D/off$r/probe.json --on $D/on$r/probe.json --json $D/overhead-off-on$r.json > /dev/null 2>&1 || { echo "FAIL: overhead $r"; ok=0; }; done
$ST $TOOL overhead --off $D/ctl1/probe.json --on $D/off1/probe.json --json $D/overhead-ctl-off1.json > /dev/null 2>&1 || ok=0
for t in ctl1 off1 on1; do echo "graph lines $t:"; cat $D/$t/home/.cache/basalt/*/engine.log 2>/dev/null | grep -i "graph" | grep -i "node" | sed 's/[0-9.]*ms//g' | sort | uniq -c | head -5; done
echo ok=$ok
} > $J/verdict.why 2>&1
grep -q "^ok=1" $J/verdict.why && echo pass > $J/verdict || echo fail > $J/verdict
exit 0
