. /var/lib/foxfire/aftershock/jobs/a06/job_a06_common.sh
BN=/nix/store/vdvwr5s7fzjigighwqk80s0gq3vhv45k-basalt-qwen4-lv02-tests-0.7.2/bin/lv02_expert_bench
[ "$(sha256sum $BN | cut -d" " -f1)" = f2a86f7e0a867e791069a937fdaf433ee7fd1ea930475839cb4b448d822d09ac ] || { echo "hash $BN" >&2; exit 2; }
L=/var/lib/foxfire/leviathan/lv02; mkdir -p $L
ST=$SERVE_PY/bin/python3; VT=/var/lib/foxfire/leviathan/lv02c_verdict.py
D=$L/lv02c-smoke; rm -rf $D; mkdir -p $D; J=$GPUQ_JOB_DIR
sha256sum $BN > $D/shas.txt
$BN --quick --json $D/bench.jsonl > $D/bench.txt 2>&1; echo $? > $D/rc
{
ok=1
[ "$(cat $D/rc)" = 0 ] && echo "ok: bench exit 0" || { echo "FAIL: bench exit $(cat $D/rc)"; ok=0; }
$ST $VT report $D/bench.jsonl --out $D/rep || ok=0
echo ok=$ok
} > $J/verdict.why 2>&1
grep -q "^ok=1" $J/verdict.why && echo pass > $J/verdict || echo fail > $J/verdict
exit 0
