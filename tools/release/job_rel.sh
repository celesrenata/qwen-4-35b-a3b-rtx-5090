# FOXFIRE release benchmark job (gpuq): tools/release/rel_bench.py on one engine (hash gated) with the profile's exact server flags and the 1 Hz telemetry
# (tools/phoenix/telemetry.sh) written beside the result. Wrapper sets NAME ENG ESHA SARGS (server flags after the port; @PROF@ = expert profile path) PHASES LEVELS
# and optionally RING=1. Verdict pass when result.json exists, the server came up, no crash, and no step failed or disagreed with the engine's own counts.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
[ "${RING:-0}" = 1 ] && export BASALT_QWEN4_OWN_MIN_RING=1
SARGS=${SARGS//@PROF@/$PROF}
O=/var/lib/foxfire/release/runs/$NAME-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
got=$(sha256sum $ENG/bin/basalt | cut -d" " -f1); gp=$(sha256sum $KVP | cut -d" " -f1)
echo "engine $ENG sha256 $got; pack $KVP sha256 $gp; ring=${RING:-0}; job $(basename $GPUQ_JOB_DIR)" | tee $O/hash.txt
[ "$got" = "$ESHA" ] && [ "$gp" = "$KV_SHA256" ] || { echo hash mismatch; exit 2; }
env | grep -E "^BASALT_" | sort > $O/env.txt
nvidia-smi --query-gpu=memory.used,temperature.gpu,power.draw,clocks.sm,clocks.mem --format=csv > $O/gpu_before.txt
free -m > $O/mem_before.txt
bash /var/lib/foxfire/phoenix/tools/telemetry.sh start $O
$SERVE_PY/bin/python3 /var/lib/foxfire/release/tools/rel_bench.py --engine $ENG --expect-engine-sha $ESHA --pack $KVP --serve-py $SERVE_PY --out $O --label $NAME \
  --server-args "$SARGS" --phases ${PHASES:-D,P} --levels ${LEVELS:-1,2,4,6,8,12,16} --tel $O/telemetry.csv > $O/run.out 2>&1
bash /var/lib/foxfire/phoenix/tools/telemetry.sh stop $O > /dev/null
tail -4 $O/run.out
$SERVE_PY/bin/python3 - $O > $GPUQ_JOB_DIR/verdict <<'PY'
import json, sys
try:
    r = json.load(open(sys.argv[1] + "/result.json"))
except Exception:
    print("fail"); sys.exit(0)
bad = [C for C, d in r["levels"].items() if d["errors"] or not d["counts_agree"]] + [x for x in r["prefill"] if x.get("error") or x.get("engine_read") is None]
print("pass" if r["up"] and not r["crash"] and not bad and "error" not in r else "unsuccessful")
PY
echo "job verdict: $(cat $GPUQ_JOB_DIR/verdict)"
exit 0
