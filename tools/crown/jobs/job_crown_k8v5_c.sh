# CROWN K8V5 Tier 0 c-suite (gpuq job on esnixi): tools/leviathan/basin_matrix.py against the crown-k8v5 engine (crown-k8v5.env, hash-gated).
# KV=k8v5|int8|nvfp4 (default k8v5; the engine fmt= name the grader reads). MODE=native|dflash, POOL_MIB (0: LV-01 whole pinning; >0: --kv-ram-pool-mib for the tiered servers, which enables c16..c20),
# TIER_ENV (KEY=VAL,... for the tiered servers, e.g. BASALT_QWEN4_KV_HOST_BACKEND=pinned), CASES (default all), TAG (output name).
# The verdict is derived by the job from matrix.json (per-case checks from the engine's own lines/counters and response bytes).
HERE=/var/lib/foxfire/crown/k8v5/jobs
. ${CROWN_ENV:-$HERE/crown-k8v5.env}
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
O=/var/lib/foxfire/crown/k8v5/c/${TAG:-$MODE-pool$POOL_MIB}/$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
got=$(sha256sum $CROWN_ENGINE/bin/basalt | cut -d" " -f1)
[ "$got" = "$CROWN_ENGINE_SHA256" ] || { echo "engine hash mismatch: $got" | tee $O/hash.txt; exit 2; }
echo "engine $CROWN_ENGINE sha256 $got mode $MODE pool_mib ${POOL_MIB:-0} tier_env ${TIER_ENV:-} cases ${CASES:-all}" | tee $O/hash.txt
$SERVE_PY/bin/python3 $HERE/basin_matrix.py --engine $CROWN_ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --mode $MODE --cases ${CASES:-all} \
  --kv ${KV:-k8v5} --pool-mib ${POOL_MIB:-0} --tier-env "${TIER_ENV:-}" --out $O/run > $O/matrix.out 2>&1
echo "matrix exit $?"; grep -E "^CASE|^VERDICT" $O/matrix.out
MINCASES=${MINCASES:-12} $SERVE_PY/bin/python3 - $O/run/matrix.json > $GPUQ_JOB_DIR/verdict <<'PY'
import json, os, sys
d = json.load(open(sys.argv[1])); st = [c["status"] for c in d["cases"].values()]
full = len(st) >= int(os.environ["MINCASES"]) and all(s in ("pass", "not_applicable") for s in st) and any(s == "pass" for s in st) and d.get("verdict") == "pass"
print("pass" if full else "fail")
PY
echo "job verdict: $(cat $GPUQ_JOB_DIR/verdict)"
exit 0
