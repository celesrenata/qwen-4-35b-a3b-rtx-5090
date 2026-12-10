. /var/lib/foxfire/aftershock/jobs/a06/job_a06_common.sh
LV=/nix/store/1ipxhb0grxjdlzrzk805pv7w4dwdq1v5-basalt-qwen4-lv02-0.7.2
chk $LV edd90dc16d08cdee2f97bd51a2678860d911e21a379c0bb1eb67e8473c1d9c03
export $(arm_env Fbal)
L=/var/lib/foxfire/leviathan/lv02; mkdir -p $L; cp /var/lib/foxfire/leviathan/lv02_stats.py $L/ 2>/dev/null
ST=$SERVE_PY/bin/python3; TOOL=/var/lib/foxfire/leviathan/lv02_stats.py
SP=/var/lib/foxfire/overclock/spec_probe2.py
probe() { # TAG ENGINE STATS_FILE_OR_EMPTY
  ( [ -n "$3" ] && export BASALT_QWEN4_LV02_STATS=$3; $ST $SP --engine $2 --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $D/$1 --modes dflash8 \
      --kinds text,code,reasoning,json,tool --conc 1,2,4,6 --nreq 8 ) || true
}
D=$L/lv02a-ncu3; rm -rf $D; mkdir -p $D; J=$GPUQ_JOB_DIR
$ST /var/lib/foxfire/leviathan/lv02_ncu.py --engine $LV --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $D --ncu /nix/store/06y381q4rmrzsabv41h1f1ryx79z7g6x-cuda13.4-nsight_compute-2026.3.1.2/bin/ncu --conc 6 --extra="--stall-seconds 0" --lines 6 --skip 2500 --count 150 || true
{
ok=1
$ST - <<PY || ok=0
import json, sys
s = json.load(open("$D/summary.json"))
k = s.get("kernels", {})
good = s.get("loaded") and s.get("profiled_launches", 0) >= 50 and any("native" in n or "grouped" in n for n in k) and all(0 <= v["l2_hit_pct_mean"] <= 100 and v["dram_mb_mean"] >= 0 for v in k.values())
print(("ok: " if good else "FAIL: ") + f"loaded={s.get('loaded')} profiled={s.get('profiled_launches')} kernels={list(k)[:6]}")
sys.exit(0 if good else 1)
PY
echo ok=$ok
} > $J/verdict.why 2>&1
grep -q "^ok=1" $J/verdict.why && echo pass > $J/verdict || echo fail > $J/verdict
exit 0
