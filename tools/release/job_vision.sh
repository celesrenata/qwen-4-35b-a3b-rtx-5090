# FOXFIRE vision test (gpuq): tools/release/vision_probe.py on the release engine with the release flags plus `--vision $VMODE`. Wrapper sets ENG ESHA NAME VMODE SARGS.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0 BASALT_QWEN4_OWN_MIN_RING=1
SARGS=${SARGS//@PROF@/$PROF}
O=/var/lib/foxfire/release/runs/$NAME-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
got=$(sha256sum $ENG/bin/basalt | cut -d" " -f1); gp=$(sha256sum $KVP | cut -d" " -f1)
[ "$got" = "$ESHA" ] && [ "$gp" = "$KV_SHA256" ] || { echo hash mismatch; exit 2; }
bash /var/lib/foxfire/phoenix/tools/telemetry.sh start $O
$SERVE_PY/bin/python3 /var/lib/foxfire/release/tools/vision_probe.py --engine $ENG --pack $KVP --serve-py $SERVE_PY --out $O --server-args "$SARGS" > $O/run.out 2>&1
bash /var/lib/foxfire/phoenix/tools/telemetry.sh stop $O > /dev/null
tail -c 3000 $O/run.out
[ -f $O/result.json ] && echo pass > $GPUQ_JOB_DIR/verdict
exit 0
