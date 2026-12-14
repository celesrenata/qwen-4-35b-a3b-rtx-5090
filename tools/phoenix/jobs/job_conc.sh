# LEVIATHAN ASCENDANT Phase V job: tools/phoenix/conc_probe.py on a candidate engine (hash-gated) with the profile's server flags.
# Wrapper sets NAME ENG ESHA CTX SESS ARGS (server flags after the fixed prefix) PHASES and optionally SEED_BASE CANCEL WARM SHORT SHORT_CTX.
# Verdict: pass when the probe ran to its end, every request of every phase returned, and no miss carried another session's code (contamination 0).
# Accuracy counts are the measurement and do not decide the verdict.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
ARGS=${ARGS//@PROF@/$PROF}
O=/var/lib/foxfire/phoenix/conc/$NAME-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
got=$(sha256sum $ENG/bin/basalt | cut -d" " -f1); gp=$(sha256sum $KVP | cut -d" " -f1)
echo "engine $ENG sha256 $got; pack $KVP sha256 $gp" | tee $O/hash.txt
[ "$got" = "$ESHA" ] && [ "$gp" = "$KV_SHA256" ] || { echo hash mismatch; exit 2; }
$SERVE_PY/bin/python3 /var/lib/foxfire/phoenix/tools/conc_probe.py --engine $ENG --serve-py $SERVE_PY --pack $KVP --out $O --ctx $CTX --sessions $SESS \
  --server-args "$ARGS" --phases ${PHASES:-A,B,C} --seed-base ${SEED_BASE:-9000} --cancel ${CANCEL:-2} --warm ${WARM:-2} --short ${SHORT:-0} --short-ctx ${SHORT_CTX:-524288} > $O/probe.out 2>&1
tail -12 $O/probe.out
$SERVE_PY/bin/python3 - $O > $GPUQ_JOB_DIR/verdict <<'PY'
import json, sys
try:
    r = json.load(open(sys.argv[1] + "/result.json"))
except Exception:
    print("fail"); sys.exit(0)
ok = bool(r["phases"]) and all(v["errors"] == 0 and (v["contaminated"] or 0) == 0 and (v["slots"] or 0) > 0 for v in r["verdict"].values())
print("pass" if ok else "unsuccessful")
PY
echo "job verdict: $(cat $GPUQ_JOB_DIR/verdict)"
exit 0
