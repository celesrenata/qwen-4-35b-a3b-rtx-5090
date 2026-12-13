. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# PHOENIX D1 E4 noise floor (docs/phoenix/INDEXER_NOISE_FLOOR.md): body of tools/crown/jobs/job_cr11_e4.sh with the deployed rc2 engine and the R0M-KV pack;
# wrapper sets ARM (R0|R1), KV=nvfp4 and EXTRA (extra server flags of the arm). Grader, seeds, probe and reference unchanged.
# CROWN CR11 estimator E4 (QUALIFICATION_PROTOCOL.md section 5), shared body of job_cr11_e4_{A,B,C}.sh. The caller sets ARM (A, B, C) and KV (int8, k8v5, nvfp4).
# Engine basalt-crown-rc-k8v5, pack crown-final/R0-dense-q8-dflash2.basalt (native mode, no --spec), FP32 indexer (no --indexer-fp8), the same lv05_ctxprobe.py,
# seeds, targets, `--reasoning low --max-tokens 6000` and AS-06 environment as job_t3_e4.sh, one server a context. The probe's own `--kv nvfp4` comes first in the
# server command and the arm's `--kv $KV` later; the engine takes the later value and the banner is checked below for kv=$KV (the engine's own banner line).
# Reference: the stored FP32 arm of lv05_ctx_think2/3 with the five CR06 replay seeds (20261212-003935-cr06-e4-ref aff1 aff4 aff22 aff33 aff38) as --ref-override
# (708/720 corrected). Verdict `pass` when the grader selftest passes, every context run produced its result.json, and cr02_e4.py's harness checks hold (720 slots
# paired, 0 prompt-token mismatches, FP8 calibration 693/720 failing the tolerance, the banner shows kv=$KV, no ungraded slot). The counts are the measurement and
# do not decide the verdict. Arm A also runs the engine-equivalence control against the crown-acc A rows (reported, not gating).
chk() { [ "$(sha256sum $1/bin/basalt | cut -d" " -f1)" = $2 ] || { echo "hash $1" >&2; exit 2; }; }
E_ENG=/nix/store/x0rs6pki3cf8ysrdq3pw4y7xx4izwbvb-basalt-qwen4-crown-rc2-0.7.2; E_SHA=549178402b3502e8d4b14c89157b93f59b97e69d930aad5a5883dc3ce88504ec
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
L=/var/lib/foxfire/leviathan/lv05
T=/var/lib/foxfire/crown/cr11/jobs
E=$E_ENG
P=$KVP
chk $E $E_SHA
[ "$(sha256sum $P | cut -d" " -f1)" = $KV_SHA256 ] || { echo "pack hash" >&2; exit 2; }
[ "$(sha256sum $L/tools/lv05_ctxprobe.py | cut -d" " -f1)" = ec2eaa323428527e6e3498fe63984b13f9bdce7863763a33606dce59d0f182e1 ] || { echo "probe hash" >&2; exit 2; }
export BASALT_QWEN4_PROMPT_WHOLE=1
export BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
B=/var/lib/foxfire/phoenix/e4/$ARM-$(basename $GPUQ_JOB_DIR)
bash /var/lib/foxfire/phoenix/tools/telemetry.sh start $B.tel
rm -rf $B; mkdir -p $B/a $B/b
sha256sum $P > $B/pack.sha256; sha256sum $E/bin/basalt > $B/engine.sha256; echo "arm $ARM kv $KV job $(basename $GPUQ_JOB_DIR)" > $B/arm.txt
$SERVE_PY/bin/python3 $L/tools/lv05_ctxprobe.py selftest > $B/selftest.txt 2>&1; st=$?
run() {
  $SERVE_PY/bin/python3 $L/tools/lv05_ctxprobe.py run --engine $E --serve-py $SERVE_PY --pack $P --decoys 4 --arm "cand=--kv $KV $EXTRA" --reasoning low --max-tokens 6000 \
    --out $B/$5/$1 --ctx $1 --seeds $2 --target $3 --seed-start $4 > $B/$5-$1.log 2>&1 || true
}
run 32768 40 25500 0 a
# stop at once when the first server did not start with the intended KV: nothing else can be valid
grep -q "kv=$KV" $B/a/32768/cand/result.json 2>/dev/null || { echo fail > $GPUQ_JOB_DIR/verdict; echo "first banner lacks kv=$KV" >&2; cp $B/a-32768.log $GPUQ_JOB_DIR/ 2>/dev/null; exit 0; }
run 131072 30 123500 0 a
run 32768 80 25500 2000 b
run 131072 60 123500 2000 b
run 262144 30 250000 2000 b
RT=$L/ctx/lv05_ctx_think2,$L/ctx/lv05_ctx_think3
RR=/var/lib/foxfire/crown/tier3/e4-ref/20261212-003935-cr06-e4-ref
OV=$RR/aff1,$RR/aff4,$RR/aff22,$RR/aff33,$RR/aff38
python3 $T/cr02_e4.py $B/a,$B/b --ref $RT --ref-override $OV --arm cand --banner kv=$KV --out $B/e4.json > $B/e4.txt 2>&1; an=$?
cp $B/e4.json $B/e4.txt $B/arm.txt $B/selftest.txt $B/pack.sha256 $B/engine.sha256 $GPUQ_JOB_DIR/ 2>/dev/null
n=0
for c in a/32768 a/131072 b/32768 b/131072 b/262144; do [ -f $B/$c/cand/result.json ] && n=$((n+1)); done
bash /var/lib/foxfire/phoenix/tools/telemetry.sh stop $B.tel > /dev/null; cp $B.tel/telemetry_summary.json $B/ 2>/dev/null
if false; then
  python3 $T/cr11_e4_failures.py control $B/a --stored /var/lib/foxfire/crown/tier3/e4/a --seeds 0,12,19,27,39 --ctx 32768 --out $B/control_A.json > $B/control_A.txt 2>&1
  cp $B/control_A.json $B/control_A.txt $GPUQ_JOB_DIR/ 2>/dev/null
fi
if [ $st = 0 ] && [ $an = 0 ] && [ $n = 5 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
