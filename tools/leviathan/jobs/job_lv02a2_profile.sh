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
D=$L/lv02a2-profile; rm -rf $D; mkdir -p $D; J=$GPUQ_JOB_DIR
R0D=/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt
. /root/integ/tools/integrated/env.sh
( export BASALT_QWEN4_LV02_STATS=$D/stats-corpus.jsonl; cd /root/integ
  $PY /root/integ/tools/integrated/inkcmp/inkbench_d.py --arm lv02-prof-D8 --out $D/corpus --work /root/integ/ink/work/work-qwen4.jsonl.gz --plan /root/integ/ink/work/plan.json \
    --passes 6:full --boot-engine $LV --pack $KVP --spec 8 --drafter dflash2 ) || true
sha256sum $LV/bin/basalt > $D/engine.sha256; sha256sum $KVP > $D/pack.sha256
probe prof $LV $D/stats-probe.jsonl
{
ok=1; chkl() { "$@" && echo "ok: $*" || { echo "FAIL: $*"; ok=0; }; }
$ST - <<PY || ok=0
import json, sys
p = json.load(open("$D/corpus/L6-full/pass.json"))
good = p["n_requests"] == 185 and p["n_ok"] == 185 and p["n_failed"] == 0 and p["n_timed_out"] == 0
print(("ok: " if good else "FAIL: ") + f"corpus {p['n_ok']}/{p['n_requests']} ok, {p['n_failed']} failed, wall {p['wall_s']:.1f} s")
sys.exit(0 if good else 1)
PY
chkl $ST $TOOL check $D/stats-corpus.jsonl --min-windows 4000 --min-engine-frac 0.9 --min-conc 5 6
chkl $ST $TOOL check $D/stats-probe.jsonl --min-windows 300 --min-engine-frac 0.9 --min-conc 1 2 4 6
$ST $TOOL summarize $D/stats-corpus.jsonl --json $D/summary-corpus.json > $D/summary-corpus.txt 2>&1 || ok=0
$ST $TOOL summarize $D/stats-probe.jsonl --json $D/summary-probe.json > $D/summary-probe.txt 2>&1 || ok=0
echo ok=$ok
} > $J/verdict.why 2>&1
grep -q "^ok=1" $J/verdict.why && echo pass > $J/verdict || echo fail > $J/verdict
exit 0
