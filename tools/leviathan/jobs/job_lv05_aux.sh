. /var/lib/foxfire/nw01/scripts/env_nw01.sh
chk() { [ "$(sha256sum $1/bin/basalt | cut -d" " -f1)" = $2 ] || { echo "hash $1" >&2; exit 2; }; }
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
L=/var/lib/foxfire/leviathan/lv05
PY312=/nix/store/4dr4iyc0j48m4f899afvjrdg39fld7sp-python3-3.12.16-env/bin/python3
# LV-05 auxiliary checks on the trace job's artifacts and one more execution-path switch.
# (1) rounding-only engine against real FP8 storage, score float for score float and selection for selection (lv05_rndcheck.py, numpy, from the trace job's files);
# (2) the four named tasks with BASALT_QWEN4_PROMPT_WHOLE=1 (the whole prompt in one pass instead of chunks), FP32 and FP8 on the lv05dbg engine.
# Verdict: pass when (1) produced its summary and every (2) run is complete and carries its own banner (lv05_trace_grade.py); the equality counts are the measurement.
DBG=/nix/store/6djqwzbgrdmw7xi3591g3kxyxxhmv5ad-basalt-qwen4-lv05-dbg-0.7.2
chk $DBG 322fefb496c73fe88cde1b6a5c84ae8ca8c579624af498517e002f6db97666d9
B=$L/aux; rm -rf $B; mkdir -p $B
$PY312 $L/tools/lv05_rndcheck.py $L/trace --out $B/rndcheck.json > $B/rndcheck.txt 2>&1; rc1=$?
W=/root/integ/ink/work/work-qwen4.jsonl.gz
BASALT_QWEN4_PROMPT_WHOLE=1 $SERVE_PY/bin/python3 $L/tools/lv05_trace_run.py --engine $DBG --serve-py $SERVE_PY --pack $KVP --work $W --out $B/pw --tasks needle-32-001,toolcall-128-017,toolcall-32-098,toolcall-32-030 --arm fp32= --arm fp8=--indexer-fp8 --windows 64 > $B/pw.log 2>&1 || true
V=$($SERVE_PY/bin/python3 $L/tools/lv05_trace_grade.py $B/pw --plan fp32:needle-32-001,toolcall-128-017,toolcall-32-098,toolcall-32-030:1:1 --plan fp8:needle-32-001,toolcall-128-017,toolcall-32-098,toolcall-32-030:1:1 --out $B/grade-pw.json 2>$B/grade.err)
if [ $rc1 = 0 ] && [ -s $B/rndcheck.json ] && [ "$V" = pass ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
