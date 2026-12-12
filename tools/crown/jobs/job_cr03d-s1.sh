. /var/lib/foxfire/nw01/scripts/env_nw01.sh
chk() { [ "$(sha256sum $1/bin/basalt | cut -d" " -f1)" = $2 ] || { echo "hash $1" >&2; exit 2; }; }
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
CR=/var/lib/foxfire/crown/idx
T=$CR/tools
PY312=/nix/store/4dr4iyc0j48m4f899afvjrdg39fld7sp-python3-3.12.16-env/bin/python3
# the probes start their servers in new sessions; on any exit or stop of this job, kill every process that carries this job's GPUQ_JOB
reap() { for f in /proc/[0-9]*/environ; do p=${f#/proc/}; p=${p%/environ}; [ "$p" = $$ ] && continue
  tr '\0' '\n' < $f 2>/dev/null | grep -qx "GPUQ_JOB=$GPUQ_JOB" && kill -KILL $p 2>/dev/null; done; }
trap 'reap; exit 143' TERM INT
trap reap EXIT
# CROWN CR-03 Stage 1: reasoning-enabled retrieval with near-duplicate decoys (lv05_ctxprobe.py, three graded slots a prompt) on the crown-idx engine for arms
# fp32,e4m3,selective; contexts 32768:80:25500,131072:60:123500,262144:30:250000 (ctx:prompts:target tokens), reasoning low, max tokens 6000, seed start 2000 (LV-05 ctx_think3's prompts), the FP8-class
# arms at the original selection budget (no BASALT_QSA_FP8_BUDGET_MULT).  One server a (context, arm), the same prompts for every arm.
# cr03_ctxanalyze.py: per arm the paired slot table against fp32 and against e4m3, exact McNemar, prompt-level McNemar, Wilson 95%.
# Verdict: pass when the graders' selftests pass and the analysis finds every arm's own startup-line tokens, its flags in the recorded command, the same seeds
# for every arm and every slot graded (harness_ok); the retrieval counts are the measurement and never decide it.
export BASALT_QWEN4_PROMPT_WHOLE=1
export BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
E=/nix/store/j2rqx7gfqdax0hywcx01l0yrl2dnabqj-basalt-qwen4-crown-idx-0.7.2
chk $E 2b2f1137924be796ba1964e505e2f03ac37b05c8ee25e6b02d8278519a7f4b30
B=$CR/stage1/cr03d-s1; rm -rf $B; mkdir -p $B
$SERVE_PY/bin/python3 $T/lv05_ctxprobe.py selftest > $B/selftest.txt 2>&1; st=$?
$SERVE_PY/bin/python3 $T/cr03_ctxanalyze.py selftest >> $B/selftest.txt 2>&1; st2=$?
$SERVE_PY/bin/python3 $T/lv05_ctxprobe.py run --engine $E --serve-py $SERVE_PY --pack $KVP --out $B/32768 --ctx 32768 --seeds 80 --target 25500 --decoys 4 --arm 'fp32=' --arm 'e4m3=--indexer-fp8' --arm 'selective=--indexer-repr e4m3 --indexer-fp32-layers 8,7,9' --reasoning low --max-tokens 6000 --seed-start 2000 > $B/32768.log 2>&1 || true
$SERVE_PY/bin/python3 $T/lv05_ctxprobe.py run --engine $E --serve-py $SERVE_PY --pack $KVP --out $B/131072 --ctx 131072 --seeds 60 --target 123500 --decoys 4 --arm 'fp32=' --arm 'e4m3=--indexer-fp8' --arm 'selective=--indexer-repr e4m3 --indexer-fp32-layers 8,7,9' --reasoning low --max-tokens 6000 --seed-start 2000 > $B/131072.log 2>&1 || true
$SERVE_PY/bin/python3 $T/lv05_ctxprobe.py run --engine $E --serve-py $SERVE_PY --pack $KVP --out $B/262144 --ctx 262144 --seeds 30 --target 250000 --decoys 4 --arm 'fp32=' --arm 'e4m3=--indexer-fp8' --arm 'selective=--indexer-repr e4m3 --indexer-fp32-layers 8,7,9' --reasoning low --max-tokens 6000 --seed-start 2000 > $B/262144.log 2>&1 || true
$SERVE_PY/bin/python3 $T/cr03_ctxanalyze.py analyze $B --out $B/analysis.json --fp32-layers 8,7,9 > $B/analyze.txt 2>&1; an=$?
cp $B/analysis.json $GPUQ_JOB_DIR/ 2>/dev/null
if [ $st = 0 ] && [ $st2 = 0 ] && [ $an = 0 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
