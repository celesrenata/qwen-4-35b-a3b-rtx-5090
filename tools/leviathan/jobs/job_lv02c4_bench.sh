. /var/lib/foxfire/aftershock/jobs/a06/job_a06_common.sh
BN=/nix/store/nnkd9rsladm4502l92xcvilb8cr1l5hh-basalt-qwen4-lv02-tests-0.7.2/bin/lv02_expert_bench
[ "$(sha256sum $BN | cut -d" " -f1)" = e064cfecf9966e310a08611eaf81e7d4d04b7b69702897c66f92a18a71a77512 ] || { echo "hash $BN" >&2; exit 2; }
L=/var/lib/foxfire/leviathan/lv02; mkdir -p $L
ST=$SERVE_PY/bin/python3; VT=/var/lib/foxfire/leviathan/lv02c_verdict.py
PD=/var/lib/foxfire/leviathan/lv02/lv02a-profile
CAP=/var/lib/foxfire/leviathan/lv02/lv02c-bench/cap
D=$L/lv02c4-bench; rm -rf $D; mkdir -p $D; J=$GPUQ_JOB_DIR
sha256sum $BN $VT > $D/shas.txt
$BN --json $D/bench-synth.jsonl  > $D/bench-synth.txt 2>&1; echo $? > $D/rc-synth
$BN --cap $CAP --json $D/bench-cap.jsonl > $D/bench-cap.txt 2>&1; echo $? > $D/rc-cap
{
ok=1; chkl() { "$@" && echo "ok: $*" || { echo "FAIL: $*"; ok=0; }; }
[ "$(cat $D/rc-synth)" = 0 ] && echo "ok: synthetic sweep exit 0" || { echo "FAIL: synthetic sweep exit $(cat $D/rc-synth)"; ok=0; }
[ "$(cat $D/rc-cap)" = 0 ] && echo "ok: captured sweep exit 0" || { echo "FAIL: captured sweep exit $(cat $D/rc-cap)"; ok=0; }
n=$(grep -c '"kernel":"control_dp4a"' $D/bench-synth.jsonl); [ "$n" = 10 ] && echo "ok: $n synthetic geometries" || { echo "FAIL: $n synthetic geometries, expected 10"; ok=0; }
chkl $ST $VT capstat $CAP --min-records 60 --min-classes 6
echo "== synthetic plans"; $ST $VT report $D/bench-synth.jsonl --mix $PD/stats-corpus.jsonl --out $D/rep-synth > $D/rep-synth.txt || ok=0; tail -3 $D/rep-synth.txt
echo "== captured plans";  $ST $VT report $D/bench-cap.jsonl --mix $PD/stats-corpus.jsonl --out $D/rep-cap > $D/rep-cap.txt || ok=0; tail -3 $D/rep-cap.txt
echo ok=$ok
} > $J/verdict.why 2>&1
grep -q "^ok=1" $J/verdict.why && echo pass > $J/verdict || echo fail > $J/verdict
exit 0
