# LV-01C correctness matrix (gpuq job on esnixi): tools/leviathan/basin_matrix.py. Reads $HERE/lv01.env (LV01_ENGINE, LV01_ENGINE_SHA256).
# MODE=native|dflash (set by the wrapper job_lv01_c_native.sh / job_lv01_c_dflash.sh). The engine is hash-gated; the verdict is derived by the
# job from matrix.json (per-case checks from the engine's own log lines/counters and response bytes), never from stdout text.
HERE=/var/lib/foxfire/leviathan/lv01/jobs
. $HERE/lv01.env
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
O=/var/lib/foxfire/leviathan/lv01/c/$MODE/$(basename $GPUQ_JOB_DIR); mkdir -p $O; ln -sfn $O /var/lib/foxfire/leviathan/lv01/c/$MODE/latest
echo fail > $GPUQ_JOB_DIR/verdict
got=$(sha256sum $LV01_ENGINE/bin/basalt | cut -d" " -f1)
[ "$got" = "$LV01_ENGINE_SHA256" ] || { echo "engine hash mismatch: $got" | tee $O/hash.txt; exit 2; }
echo "engine $LV01_ENGINE sha256 $got mode $MODE cases ${LV01_CASES:-all}" | tee $O/hash.txt
$SERVE_PY/bin/python3 $HERE/basin_matrix.py --engine $LV01_ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --mode $MODE --cases ${LV01_CASES:-all} --out $O/run > $O/matrix.out 2>&1
echo "matrix exit $?"; grep -E "^CASE|^VERDICT" $O/matrix.out
$SERVE_PY/bin/python3 - $O/run/matrix.json > $GPUQ_JOB_DIR/verdict <<'PY'
import json, sys
d = json.load(open(sys.argv[1])); st = [c["status"] for c in d["cases"].values()]
full = len(st) >= 12 and all(s in ("pass", "not_applicable") for s in st) and any(s == "pass" for s in st) and d.get("verdict") == "pass"
print("pass" if full else ("partial" if st and all(s in ("pass", "not_applicable") for s in st) else "fail"))
PY
echo "job verdict: $(cat $GPUQ_JOB_DIR/verdict)"
exit 0
