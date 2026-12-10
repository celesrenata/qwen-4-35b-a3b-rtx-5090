. /var/lib/foxfire/aftershock/jobs/a06/job_a06_common.sh
LV=/nix/store/xdvpjn8cijcmdrlsdr3w3xfzr54mzny7-basalt-qwen4-lv02-0.7.2
chk $LV 7f9e617fe298bebc2074845c61af9ea955c26479161c21b1c67d10f7854d382c
export $(arm_env Fbal)
L=/var/lib/foxfire/leviathan/lv02; mkdir -p $L; cp /var/lib/foxfire/leviathan/lv02_stats.py $L/ 2>/dev/null
ST=$SERVE_PY/bin/python3; TOOL=/var/lib/foxfire/leviathan/lv02_stats.py
SP=/var/lib/foxfire/overclock/spec_probe2.py
PD=/var/lib/foxfire/leviathan/lv02/lv02a2-profile
D=$L/lv02i2-screen; rm -rf $D; mkdir -p $D; J=$GPUQ_JOB_DIR
# the measured union table (rows -> distinct experts a layer) of the profile job's own windows
$ST $TOOL union-table $PD/stats-corpus.jsonl $PD/stats-probe.jsonl --out $D/union.txt > /dev/null 2>&1 || true
UN=$D/union.txt
probe() { # TAG ENGINE MODE STATS_FILE_OR_EMPTY [ENV=VAL ...]
  ( t=$1; e=$2; m=$3; s=$4; shift 4; for kv in "$@"; do export "$kv"; done
    [ -n "$s" ] && export BASALT_QWEN4_LV02_STATS=$s
    $ST $SP --engine $e --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $D/$t --modes $m \
      --kinds text,code,reasoning,json,tool --conc 1,2,4,6 --nreq 8 $EQC ) || true
}
probe C0a $LV dflash8 $D/stats-C0a.jsonl
probe C1 $LV dflash8 $D/stats-C1.jsonl BASALT_EXP_DRAFT_COST=1
probe S4 $LV dflash4 $D/stats-S4.jsonl
probe S6 $LV dflash6 $D/stats-S6.jsonl
probe A1 $LV dflash8 $D/stats-A1.jsonl BASALT_QWEN4_LV02_ADAPT=1 BASALT_QWEN4_LV02_ADAPT_UNION=$UN
probe C0b $LV dflash8 $D/stats-C0b.jsonl
{
ok=1
[ -s $UN ] && echo "ok: union table $(wc -l < $UN) points" || { echo "FAIL: no union table"; ok=0; }
for t in C0a C1 S4 S6 A1 C0b; do [ -s $D/$t/probe.json ] || { echo "FAIL: no probe $t"; ok=0; }; done
$ST $TOOL arms C0a=$D/stats-C0a.jsonl C1=$D/stats-C1.jsonl S4=$D/stats-S4.jsonl S6=$D/stats-S6.jsonl A1=$D/stats-A1.jsonl C0b=$D/stats-C0b.jsonl \
   --control C0a C0b --min-windows 200 --conc 1 2 4 6 --json $D/arms.json > $D/arms.txt 2>&1 && echo "ok: arms table valid" || { echo "FAIL: arms table"; ok=0; }
$ST - > $D/winner.txt <<PY || ok=0
import json
print(json.load(open("$D/arms.json"))["winner"] or "none")
PY
echo "winner: $(cat $D/winner.txt)"
$ST - <<PY || ok=0
import json
for t in ("C0a", "C1", "S4", "S6", "A1", "C0b"):
    m = next(iter(json.load(open(f"$D/{t}/probe.json"))["modes"].values()))
    cells = [c["aggregate_tok_s"] for c in m["cells"] if "aggregate_tok_s" in c]
    print(f"tok/s {t}: mean of {len(cells)} cells {sum(cells) / max(1, len(cells)):.1f}")
PY
echo ok=$ok
} > $J/verdict.why 2>&1
grep -q "^ok=1" $J/verdict.why && echo pass > $J/verdict || echo fail > $J/verdict
exit 0
