# LV-01 smoke (gpuq job on esnixi). Reads $HERE/lv01.env (LV01_ENGINE, LV01_ENGINE_SHA256, LV01_TESTS) and $HERE/lv01_smoke.py, both rsynced there.
# 1. engine and tests binaries are hash-gated;  2. kv_stream_parity (GPU, NVFP4 single/segment/union forms): exit status AND its own
# "N failures" lines are read;  3. lv01_smoke.py: resident vs streamed NVFP4 serve.  The verdict is pass only when all three pass.
HERE=/var/lib/foxfire/leviathan/lv01/jobs
. $HERE/lv01.env
STEPS=${LV01_STEPS:-parity,serve}   # which parts run; a skipped part makes the verdict "partial" (never "pass")
LINES=${LV01_LINES:-1800}   # ~31K-token prompts: more than the 20,480 hot cells, so batch windows must gather from RAM
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
O=/var/lib/foxfire/leviathan/lv01/smoke-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
got=$(sha256sum $LV01_ENGINE/bin/basalt | cut -d" " -f1)
[ "$got" = "$LV01_ENGINE_SHA256" ] || { echo "engine hash mismatch: $got" | tee $O/hash.txt; exit 2; }
echo "engine $LV01_ENGINE sha256 $got" | tee $O/hash.txt
if [[ ,$STEPS, == *,sanitize,* ]]; then   # debugging: compute-sanitizer over chosen kv_stream_parity sections (LV01_SAN_ARGS); never part of a pass
  # the system (CUDA 13.5) compute-sanitizer aborts at start on esnixi (protobuf descriptor check, even on /bin/true); 13.3 starts
  SAN=${LV01_SAN:-/nix/store/v1p0qx8lf90hhsacahl0842mk7rgy5mv-cuda13.3-cuda_sanitizer_api-13.3.75/bin/compute-sanitizer}
  $SAN --tool memcheck --print-limit 20 $LV01_TESTS/bin/kv_stream_parity $LV01_SAN_ARGS > $O/sanitizer.out 2>&1; echo "sanitizer exit $?"; head -60 $O/sanitizer.out
fi
if [[ ,$STEPS, == *,parity,* ]]; then
PAR=$(ls $LV01_TESTS/bin/kv_stream_parity $LV01_TESTS/tests/kv_stream_parity $LV01_TESTS/libexec/kv_stream_parity 2>/dev/null | head -1)
echo "parity binary: $PAR sha256 $(sha256sum $PAR | cut -d' ' -f1)" | tee -a $O/hash.txt
$PAR > $O/parity.out 2>&1; PRC=$?
echo "parity exit $PRC"; tail -30 $O/parity.out
$SERVE_PY/bin/python3 - $O/parity.out $PRC <<'PY' > $O/parity.verdict
import re, sys
t = open(sys.argv[1]).read(); rc = int(sys.argv[2])
need = [r"nvfp4: \d+ batches.*, 0 failures", r"nvfp4 ring restore: identical", r"nvfp4 ring save: identical",
        r"nvfp4 rejected tail round 0 \(speculative\): identical", r"nvfp4 rejected tail round 1 \(overwritten\): identical",
        r"segments nvfp4: \d+ windows.*; 0 failures", r"nvfp4 union: \d+ rounds of 8 rows.*overflow 0, 0 failures",
        r"q4_0 union: \d+ rounds of 8 rows.*overflow 0, 0 failures", r"segments int8: \d+ windows.*; 0 failures"]
ok = rc == 0 and t.rstrip().endswith("PASS") and all(re.search(p, t) for p in need) and "DIFFERS" not in t
print("pass" if ok else "fail")
PY
echo "parity verdict: $(cat $O/parity.verdict)"
else echo skipped > $O/parity.verdict; echo "parity skipped (STEPS=$STEPS)"; fi
if [[ ,$STEPS, == *,serve,* ]]; then
$SERVE_PY/bin/python3 $HERE/lv01_smoke.py --engine $LV01_ENGINE --armf-engine /nix/store/7yi0zzqvnbqyqcbnhn8z6hsjzn885gpq-basalt-qwen4-as06-f-0.7.2 --armf-sha256 dcf154e893d83193d1327252237d97392bad4ccd2055e0b9dd3a441086f3c619 --serve-py $SERVE_PY --pack $KVP --lines $LINES --out $O/serve > $O/serve.out 2>&1
tail -45 $O/serve.out
SV=$(tail -1 $O/serve.out | sed -n 's/^VERDICT //p')
echo "serve verdict: $SV"
else SV=skipped; echo "serve skipped (STEPS=$STEPS)"; fi
PV=$(cat $O/parity.verdict)
if [ "$PV" = pass ] && [ "$SV" = pass ]; then echo pass > $GPUQ_JOB_DIR/verdict
elif [ "$PV" = fail ] || [ "$SV" = fail ]; then echo fail > $GPUQ_JOB_DIR/verdict
else echo partial > $GPUQ_JOB_DIR/verdict; fi
echo "job verdict: $(cat $GPUQ_JOB_DIR/verdict) (parity $PV, serve $SV)"
exit 0
