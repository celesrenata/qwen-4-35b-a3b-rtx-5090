. /var/lib/foxfire/aftershock/jobs/a06/job_a06_common.sh
BN=/nix/store/vdvwr5s7fzjigighwqk80s0gq3vhv45k-basalt-qwen4-lv02-tests-0.7.2/bin/lv02_expert_bench
[ "$(sha256sum $BN | cut -d" " -f1)" = f2a86f7e0a867e791069a937fdaf433ee7fd1ea930475839cb4b448d822d09ac ] || { echo "hash $BN" >&2; exit 2; }
L=/var/lib/foxfire/leviathan/lv02; mkdir -p $L
ST=$SERVE_PY/bin/python3
D=$L/lv02c-ncu2; rm -rf $D; mkdir -p $D; J=$GPUQ_JOB_DIR
$ST /var/lib/foxfire/leviathan/lv02c_ncu.py --bench $BN --ncu /nix/store/06y381q4rmrzsabv41h1f1ryx79z7g6x-cuda13.4-nsight_compute-2026.3.1.2/bin/ncu --out $D --rows 8,24 --layers 4 --count 300 > $D/summary.txt 2>&1 || true
{
ok=1
$ST - <<PY || ok=0
import json, sys
s = json.load(open("$D/summary.json"))
k = s["kernels"]
good = s["profiled_launches"] >= 100 and any("gu_kernel" in n for n in k) and any("gu_kernel" not in n and "down_kernel" not in n and "prep_kernel" not in n for n in k) \
    and all(0 <= v["l2_hit_pct_mean"] <= 100 and v["l2_read_mb_mean"] >= v["l2_miss_read_mb_mean"] >= 0 for v in k.values())
print(("ok: " if good else "FAIL: ") + f"profiled={s['profiled_launches']} kernels={len(k)}")
sys.exit(0 if good else 1)
PY
echo ok=$ok
} > $J/verdict.why 2>&1
grep -q "^ok=1" $J/verdict.why && echo pass > $J/verdict || echo fail > $J/verdict
exit 0
