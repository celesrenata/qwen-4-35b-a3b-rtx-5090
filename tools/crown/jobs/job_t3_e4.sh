. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# CROWN Tier 3, estimator E4: the finalist (R0-dense-q8 pack, --kv int8, crown-acc engine, FP32 indexer) on the 720 reasoning-enabled retrieval slots of
# LV-05 (lv05_ctx_think2 seeds 0 and lv05_ctx_think3 seeds 2000: the same contexts, targets, decoys, seeds, reasoning low, 6000 tokens, the same AS-06 environment),
# one server a context. Analysis: tools/crown/cr02_e4.py against the stored FP32 arm. The verdict is `pass` when the grader selftest passes, every run finished,
# and cr02_e4.py's harness checks hold (720 slots paired, FP8 calibration reproduces 693/720 and fails the tolerance, the banner shows kv=int8). The counts are the measurement.
chk() { [ "$(sha256sum $1/bin/basalt | cut -d" " -f1)" = $2 ] || { echo "hash $1" >&2; exit 2; }; }
L=/var/lib/foxfire/leviathan/lv05
W=/var/lib/foxfire/crown/work
E=/nix/store/2mxa4ap29azwamwsimn80a1ksfgc27dd-basalt-qwen4-crown-acc-0.7.2
P=/var/lib/foxfire/packs-candidates/crown-acc/R0-dense-q8.basalt
chk $E b70a27b4c71e6c9ff1ea565497cd9a82e50a28f9b08e0ae18ca88e60bc4bb5b1
[ "$(sha256sum $P | cut -d" " -f1)" = def0a9161a3766cfaf92e0ccdc69d4c8b02c78b4438d3c3912bc11ddde0389c8 ] || { echo "pack hash" >&2; exit 2; }
export BASALT_QWEN4_PROMPT_WHOLE=1
export BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
B=/var/lib/foxfire/crown/tier3/e4; rm -rf $B; mkdir -p $B/a $B/b
sha256sum $P > $B/pack.sha256; sha256sum $E/bin/basalt > $B/engine.sha256
$SERVE_PY/bin/python3 $L/tools/lv05_ctxprobe.py selftest > $B/selftest.txt 2>&1; st=$?
# the probe's own `--kv nvfp4` comes first in the server command, the arm's `--kv int8` after it; the engine takes the later value and the banner is checked below
run() {
  $SERVE_PY/bin/python3 $L/tools/lv05_ctxprobe.py run --engine $E --serve-py $SERVE_PY --pack $P --decoys 4 --arm "cand=--kv int8" --reasoning low --max-tokens 6000 \
    --out $B/$5/$1 --ctx $1 --seeds $2 --target $3 --seed-start $4 > $B/$5-$1.log 2>&1 || true
}
run 32768 40 25500 0 a
# stop at once when the first server did not start with the int8 KV: nothing else can be valid
grep -q "kv=int8" $B/a/32768/cand/result.json 2>/dev/null || { echo fail > $GPUQ_JOB_DIR/verdict; echo "first banner lacks kv=int8" >&2; exit 0; }
run 131072 30 123500 0 a
run 32768 80 25500 2000 b
run 131072 60 123500 2000 b
run 262144 30 250000 2000 b
RT=$L/ctx/lv05_ctx_think2,$L/ctx/lv05_ctx_think3
python3 $W/cr02_e4.py $B/a,$B/b --ref $RT --arm cand --banner kv=int8 --out $B/e4.json > $B/e4.txt 2>&1; an=$?
cp $B/e4.json $GPUQ_JOB_DIR/ 2>/dev/null
if [ $st = 0 ] && [ $an = 0 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
