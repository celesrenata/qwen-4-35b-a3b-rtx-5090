. /var/lib/foxfire/nw01/scripts/env_nw01.sh
chk() { [ "$(sha256sum $1/bin/basalt | cut -d" " -f1)" = $2 ] || { echo "hash $1" >&2; exit 2; }; }
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
L=/var/lib/foxfire/leviathan/lv05
PY312=/nix/store/4dr4iyc0j48m4f899afvjrdg39fld7sp-python3-3.12.16-env/bin/python3
# LV-05 FP32 vs FP8 indexer long-context probe (near-duplicate decoys, lv05_ctxprobe.py) on the AS-06 arm F engine, FP8 at the original selection
# budget (no BASALT_QSA_FP8_BUDGET_MULT).  Contexts 32768:80:25500,131072:60:123500,262144:30:250000 (ctx:prompts, three graded slots a prompt), decoys 4.  One server a (context, arm), same prompts.
# Verdict: pass when the grader's selftest passes and the analysis finds both arms' own banner lines (indexer-fp8 present only on the FP8 arm) and every
# slot graded; the FP32 and FP8 counts are the measurement and do not decide the verdict.
export BASALT_QWEN4_PROMPT_WHOLE=1
export BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
E=/nix/store/7yi0zzqvnbqyqcbnhn8z6hsjzn885gpq-basalt-qwen4-as06-f-0.7.2
chk $E dcf154e893d83193d1327252237d97392bad4ccd2055e0b9dd3a441086f3c619
B=$L/ctx/lv05_ctx_think3; rm -rf $B; mkdir -p $B
$SERVE_PY/bin/python3 $L/tools/lv05_ctxprobe.py selftest > $B/selftest.txt 2>&1; st=$?
$SERVE_PY/bin/python3 $L/tools/lv05_ctxprobe.py run --engine $E --serve-py $SERVE_PY --pack $KVP --out $B/32768 --ctx 32768 --seeds 80 --target 25500 --decoys 4 --arm fp32= --arm fp8=--indexer-fp8 --reasoning low --max-tokens 6000 --seed-start 2000 > $B/32768.log 2>&1 || true
$SERVE_PY/bin/python3 $L/tools/lv05_ctxprobe.py run --engine $E --serve-py $SERVE_PY --pack $KVP --out $B/131072 --ctx 131072 --seeds 60 --target 123500 --decoys 4 --arm fp32= --arm fp8=--indexer-fp8 --reasoning low --max-tokens 6000 --seed-start 2000 > $B/131072.log 2>&1 || true
$SERVE_PY/bin/python3 $L/tools/lv05_ctxprobe.py run --engine $E --serve-py $SERVE_PY --pack $KVP --out $B/262144 --ctx 262144 --seeds 30 --target 250000 --decoys 4 --arm fp32= --arm fp8=--indexer-fp8 --reasoning low --max-tokens 6000 --seed-start 2000 > $B/262144.log 2>&1 || true
$SERVE_PY/bin/python3 $L/tools/lv05_ctxprobe.py analyze $B --out $B/analysis.json > $B/analyze.txt 2>&1; an=$?
cp $B/analysis.json $GPUQ_JOB_DIR/ 2>/dev/null
if [ $st = 0 ] && [ $an = 0 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
