. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# CROWN CR-06, E4 repair: replay the FP32-indexer reference arm (R0M-KV pack, --kv nvfp4, no --indexer-fp8) under the CURRENT lv05_ctxprobe.py for the 32K seeds
# whose stored reference rows predate per-seed prompt sizing (commit c2e19763): seeds 1, 4, 22, 33, 38 (lv05_ctx_think2, seed start 0). Nothing is dropped or loosened.
# Engine-equivalence control: five unaffected seeds (0, 12, 19, 27, 39) replayed the same way; their slot outcomes and prompt_tokens must equal the stored reference
# rows. If the control differs on any slot the replay is not valid evidence, and the whole seed-start-0 32K reference arm (40 seeds) is rerun under the current probe
# instead and used as the override. Verdict `pass` only when the grader selftest passes, every replayed slot is graded, each banner shows kv=nvfp4, no server command
# has --indexer-fp8, and the control matched or the full-arm fallback finished with the same structural checks. The corrected E4 counts are the measurement.
chk() { [ "$(sha256sum $1/bin/basalt | cut -d" " -f1)" = $2 ] || { echo "hash $1" >&2; exit 2; }; }
L=/var/lib/foxfire/leviathan/lv05
W=/var/lib/foxfire/crown/work/cr06
E=/nix/store/2mxa4ap29azwamwsimn80a1ksfgc27dd-basalt-qwen4-crown-acc-0.7.2
P=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
chk $E b70a27b4c71e6c9ff1ea565497cd9a82e50a28f9b08e0ae18ca88e60bc4bb5b1
[ "$(sha256sum $P | cut -d" " -f1)" = 713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c ] || { echo "pack hash" >&2; exit 2; }
[ "$(sha256sum $L/tools/lv05_ctxprobe.py | cut -d" " -f1)" = ec2eaa323428527e6e3498fe63984b13f9bdce7863763a33606dce59d0f182e1 ] || { echo "probe hash" >&2; exit 2; }
export BASALT_QWEN4_PROMPT_WHOLE=1
export BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
B=/var/lib/foxfire/crown/tier3/e4-ref/$(basename $GPUQ_JOB_DIR); rm -rf $B; mkdir -p $B
RT=$L/ctx/lv05_ctx_think2,$L/ctx/lv05_ctx_think3
CAND=/var/lib/foxfire/crown/tier3/e4/a,/var/lib/foxfire/crown/tier3/e4/b
sha256sum $P > $B/pack.sha256; sha256sum $E/bin/basalt > $B/engine.sha256
$SERVE_PY/bin/python3 $L/tools/lv05_ctxprobe.py selftest > $B/selftest.txt 2>&1; st=$?
# the probe's own `--kv nvfp4` is the arm's KV; the arm adds no flag (no --indexer-fp8), so the indexer is FP32
run() {   # $1 out dir, $2 seeds, $3 seed start
  $SERVE_PY/bin/python3 $L/tools/lv05_ctxprobe.py run --engine $E --serve-py $SERVE_PY --pack $P --decoys 4 --arm "fp32" --reasoning low --max-tokens 6000 \
    --out $1/32768 --ctx 32768 --seeds $2 --target 25500 --seed-start $3 > $1.log 2>&1 || true
}
AFF="1 4 22 33 38"; CTL="0 12 19 27 39"
OV=""; CT=""
for s in $AFF; do run $B/aff$s 1 $s; OV="$OV,$B/aff$s"; done
for s in $CTL; do run $B/ctl$s 1 $s; CT="$CT,$B/ctl$s"; done
OV=${OV#,}; CT=${CT#,}
python3 $W/cr06_e4_control.py $OV > $B/aff.json 2>&1; sa=$?
python3 $W/cr06_e4_control.py $CT --ref $RT > $B/ctl.json 2>&1; sc=$?
match=$(python3 -c "import json;print(json.load(open('$B/ctl.json'))['control_matches'])" 2>/dev/null)
echo "affected structural rc=$sa; control structural rc=$sc; control matches=$match" | tee $B/decision.txt
USE=$OV; fb=0
if [ "$match" != "True" ] || [ $sc != 0 ]; then
  # fallback: the control disagrees, so the replay is not valid; rerun the whole seed-start-0 32K reference arm under the current probe
  fb=1; run $B/full 40 0; USE=$B/full
  python3 $W/cr06_e4_control.py $USE > $B/full.json 2>&1; sa=$?
  echo "fallback: whole 40-seed arm; structural rc=$sa" | tee -a $B/decision.txt
fi
python3 $W/cr02_e4.py $CAND --ref $RT --ref-override $USE --arm cand --banner kv=int8 --out $B/e4_corrected.json > $B/e4_corrected.txt 2>&1; an=$?
cp $B/e4_corrected.json $B/e4_corrected.txt $B/decision.txt $B/aff.json $B/ctl.json $GPUQ_JOB_DIR/ 2>/dev/null
if [ $st = 0 ] && [ $sa = 0 ] && [ $an = 0 ] && { [ $fb = 1 ] || [ $sc = 0 ]; }; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
