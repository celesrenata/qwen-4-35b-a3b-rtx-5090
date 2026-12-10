# LV-01D boot probes (gpuq job): boots each configuration without sending requests and records the engine's own accounting (per-slot bytes, expert
# slots, free VRAM, pinned K/V) so the pre-flight model is fitted from measured numbers. Verdict: pass when every probe produced a result.json with the
# engine's slot-bytes line or a recorded refusal (a probe that crashed without either counts fail).
HERE=/var/lib/foxfire/leviathan/lv01/jobs
. $HERE/lv01.env
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
O=/var/lib/foxfire/leviathan/lv01/d/probe-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
got=$(sha256sum $LV01_ENGINE/bin/basalt | cut -d" " -f1)
[ "$got" = "$LV01_ENGINE_SHA256" ] || { echo "engine hash mismatch: $got" | tee $O/hash.txt; exit 2; }
echo "engine $LV01_ENGINE sha256 $got" | tee $O/hash.txt
probe() { # tag sessions ctx idx res spec
  mkdir -p $O/$1
  $SERVE_PY/bin/python3 $HERE/basin_capacity.py --engine $LV01_ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $O/$1 --tag $1 --sessions $2 --ctx $3 --indexer $4 --kv-resident $5 --spec ${6:-native} --probe-only --no-preflight > $O/$1/stdout.txt 2>&1
  echo "$1 rc $?: $(grep ^RESULT $O/$1/stdout.txt)"
}
probe p01-res-262k-fp8-1   1 262144  fp8  0
probe p02-t20-262k-fp8-1   1 262144  fp8  20480
probe p03-t20-262k-fp32-1  1 262144  fp32 20480
probe p04-t40-262k-fp8-1   1 262144  fp8  40960
probe p05-t20-512k-fp8-1   1 524288  fp8  20480
probe p06-t20-512k-fp32-1  1 524288  fp32 20480
probe p07-t20-1m-fp8-1     1 1048000 fp8  20480
probe p08-t20-1m-fp32-1    1 1048000 fp32 20480
probe p09-t20-262k-fp8-2   2 262144  fp8  20480
probe p10-t20-262k-fp8-8   8 262144  fp8  20480
probe p11-t20-262k-fp8-16  16 262144 fp8  20480
probe p12-t20-512k-fp8-2   2 524288  fp8  20480
probe p13-t20-262k-fp8-2-d8 2 262144 fp8  20480 dflash8
probe p14-t20-262k-fp8-16-d8 16 262144 fp8 20480 dflash8
probe p15-res-262k-fp8-8   8 262144  fp8  0
$SERVE_PY/bin/python3 - $O > $GPUQ_JOB_DIR/verdict <<'PY'
import json, sys, glob
rs = [json.load(open(f)) for f in sorted(glob.glob(sys.argv[1] + "/*/result.json"))]
ok = len(rs) == 15 and all(((r.get("boot") or {}).get("slot_bytes")) or r["status"] == "boot_failed" and r.get("why", {}).get("problem_lines") for r in rs)
print("pass" if ok else "fail")
PY
echo "job verdict: $(cat $GPUQ_JOB_DIR/verdict)"
exit 0
