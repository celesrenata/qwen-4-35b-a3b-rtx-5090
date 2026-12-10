. /var/lib/foxfire/aftershock/jobs/a06/job_a06_common.sh
BN=/nix/store/awc7incm5561al6a322rh9j1zj57pvjz-basalt-qwen4-lv02-tests-0.7.2/bin/lv02_expert_bench
[ "$(sha256sum $BN | cut -d" " -f1)" = 0bd291cbec1bcede5cf92bfb5745e4ac4b15e762fb904eadedaec1a4a5542b8e ] || { echo "hash $BN" >&2; exit 2; }
L=/var/lib/foxfire/leviathan/lv02; mkdir -p $L
ST=$SERVE_PY/bin/python3; VT=/var/lib/foxfire/leviathan/lv02c_verdict.py
PD=/var/lib/foxfire/leviathan/lv02/lv02a-profile
CAP=/var/lib/foxfire/leviathan/lv02/lv02c-bench/cap
D=$L/lv02c5-bench; rm -rf $D; mkdir -p $D; J=$GPUQ_JOB_DIR
sha256sum $BN $VT > $D/shas.txt
for r in 1 2; do   # two repeats of each sweep: the spread between them is the noise of the comparison
  $BN --json $D/bench-synth-$r.jsonl  > $D/bench-synth-$r.txt 2>&1; echo $? > $D/rc-synth-$r
  $BN --cap $CAP --json $D/bench-cap-$r.jsonl > $D/bench-cap-$r.txt 2>&1; echo $? > $D/rc-cap-$r
done
{
ok=1; chkl() { "$@" && echo "ok: $*" || { echo "FAIL: $*"; ok=0; }; }
for r in 1 2; do
  [ "$(cat $D/rc-synth-$r)" = 0 ] && echo "ok: synthetic sweep $r exit 0" || { echo "FAIL: synthetic sweep $r exit $(cat $D/rc-synth-$r)"; ok=0; }
  [ "$(cat $D/rc-cap-$r)" = 0 ] && echo "ok: captured sweep $r exit 0" || { echo "FAIL: captured sweep $r exit $(cat $D/rc-cap-$r)"; ok=0; }
  n=$(grep -c '"kernel":"control_tile"' $D/bench-synth-$r.jsonl); [ "$n" = 10 ] && echo "ok: $n synthetic geometries (repeat $r)" || { echo "FAIL: $n synthetic geometries, expected 10"; ok=0; }
done
chkl $ST $VT capstat $CAP --min-records 60 --min-classes 6
for r in 1 2; do
  echo "== synthetic plans, repeat $r"; $ST $VT report $D/bench-synth-$r.jsonl --mix $PD/stats-corpus.jsonl --out $D/rep-synth-$r > $D/rep-synth-$r.txt || ok=0; tail -2 $D/rep-synth-$r.txt
  echo "== captured plans, repeat $r";  $ST $VT report $D/bench-cap-$r.jsonl --mix $PD/stats-corpus.jsonl --out $D/rep-cap-$r > $D/rep-cap-$r.txt || ok=0; tail -2 $D/rep-cap-$r.txt
done
echo ok=$ok
} > $J/verdict.why 2>&1
grep -q "^ok=1" $J/verdict.why && echo pass > $J/verdict || echo fail > $J/verdict
exit 0
