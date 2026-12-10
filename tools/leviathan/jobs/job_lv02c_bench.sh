. /var/lib/foxfire/aftershock/jobs/a06/job_a06_common.sh
LV=/nix/store/fsvfgvaxrakkz0ssw4l8i2d1rzbkpykd-basalt-qwen4-lv02-0.7.2
chk $LV 25ab2d13412b917a5aeefdf27c30fc21b74b61ee70d13ecd46a385b02ab255e6
BN=/nix/store/vdvwr5s7fzjigighwqk80s0gq3vhv45k-basalt-qwen4-lv02-tests-0.7.2/bin/lv02_expert_bench
[ "$(sha256sum $BN | cut -d" " -f1)" = f2a86f7e0a867e791069a937fdaf433ee7fd1ea930475839cb4b448d822d09ac ] || { echo "hash $BN" >&2; exit 2; }
export $(arm_env Fbal)
L=/var/lib/foxfire/leviathan/lv02; mkdir -p $L
ST=$SERVE_PY/bin/python3; VT=/var/lib/foxfire/leviathan/lv02c_verdict.py
SP=/var/lib/foxfire/overclock/spec_probe2.py
PD=/var/lib/foxfire/leviathan/lv02/lv02a-profile
D=$L/lv02c-bench; rm -rf $D; mkdir -p $D/cap; J=$GPUQ_JOB_DIR
sha256sum $LV/bin/basalt $BN > $D/shas.txt
# 1: the kernels on sampled plans (the measured multiplicity law), synthetic activations
$BN --json $D/bench-synth.jsonl  > $D/bench-synth.txt 2>&1; echo $? > $D/rc-synth
# 2: the engine's own FFN inputs and routed ids, synthetic prompts only; every 12th window of five layers, kept on this host
( export BASALT_QWEN4_LV02_CAP=$D/cap BASALT_QWEN4_LV02_CAP_EVERY=12 BASALT_QWEN4_LV02_CAP_MAX=600
  $ST $SP --engine $LV --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $D/probe --modes dflash8 \
    --kinds text,code,reasoning,json,tool --conc 1,2,4,6 --nreq 8 ) || true
# 3: the kernels on the captured plans and rows
$BN --cap $D/cap --json $D/bench-cap.jsonl > $D/bench-cap.txt 2>&1; echo $? > $D/rc-cap
{
ok=1; chkl() { "$@" && echo "ok: $*" || { echo "FAIL: $*"; ok=0; }; }
[ "$(cat $D/rc-synth)" = 0 ] && echo "ok: synthetic sweep exit 0" || { echo "FAIL: synthetic sweep exit $(cat $D/rc-synth)"; ok=0; }
[ "$(cat $D/rc-cap)" = 0 ] && echo "ok: captured sweep exit 0" || { echo "FAIL: captured sweep exit $(cat $D/rc-cap)"; ok=0; }
n=$(grep -c '"kernel":"control_dp4a"' $D/bench-synth.jsonl); [ "$n" = 10 ] && echo "ok: $n synthetic geometries" || { echo "FAIL: $n synthetic geometries, expected 10"; ok=0; }
chkl $ST $VT capstat $D/cap --min-records 60 --min-classes 6
echo "== synthetic plans"; $ST $VT report $D/bench-synth.jsonl --mix $PD/stats-corpus.jsonl --out $D/rep-synth > $D/rep-synth.txt || ok=0; tail -3 $D/rep-synth.txt
echo "== captured plans";  $ST $VT report $D/bench-cap.jsonl --mix $PD/stats-corpus.jsonl --out $D/rep-cap > $D/rep-cap.txt || ok=0; tail -3 $D/rep-cap.txt
echo ok=$ok
} > $J/verdict.why 2>&1
grep -q "^ok=1" $J/verdict.why && echo pass > $J/verdict || echo fail > $J/verdict
exit 0
