# LV-01D helper: which instruction runs greedy generation to the length limit (graded by usage.completion_tokens and finish_reason from the engine response).
HERE=/var/lib/foxfire/leviathan/lv01/jobs
. $HERE/lv01.env
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
O=/var/lib/foxfire/leviathan/lv01/d/instr-$(basename $GPUQ_JOB_DIR); mkdir -p $O; echo fail > $GPUQ_JOB_DIR/verdict
[ "$(sha256sum $LV01_ENGINE/bin/basalt | cut -d" " -f1)" = "$LV01_ENGINE_SHA256" ] || exit 2
$SERVE_PY/bin/python3 $HERE/instr_probe.py $LV01_ENGINE $SERVE_PY $KVP $PROF $O > $O/out.txt 2>&1
$SERVE_PY/bin/python3 - $O/instr.json > $GPUQ_JOB_DIR/verdict <<'PY'
import json, sys
r = json.load(open(sys.argv[1])); print("pass" if len(r) == 8 and any(x["finish"] == "length" for x in r) else "fail")
PY
exit 0
