. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# CROWN CR11 family E screen, stage 4 (shared body of job_cr11_e{1,2}_ret.sh; the caller sets ENAME): the 32K retrieval slice of E4 for the candidate pack (E_PACK of cr11_<ename>.env):
# 40 seeds from seed start 0 (120 slots, the slice job_cr11_e4_A.sh also runs for pack A), --kv int8, FP32 indexer, reasoning low, 6000 tokens, the AS-06 environment, the same
# lv05_ctxprobe.py (hash checked). The comparison with pack A's rows of the same seeds and with the stored FP32 reference is made by tools/crown/cr11_e_screen_report.py.
# Verdict `pass` when the grader selftest passes, the run wrote its result.json, the engine's banner line shows kv=int8, and all 120 slots are graded. The counts are the measurement.
. /var/lib/foxfire/crown/cr11/jobs/cr11.env
. /var/lib/foxfire/crown/cr11/jobs/cr11_$(echo $ENAME | tr A-Z a-z).env
L=/var/lib/foxfire/leviathan/lv05
E=$CR11_ENGINE
P=$E_PACK
[ "$(sha256sum $E/bin/basalt | cut -d" " -f1)" = $CR11_ENGINE_SHA256 ] || { echo "engine hash" >&2; exit 2; }
[ "$(sha256sum $P | cut -d" " -f1)" = $E_SHA256 ] || { echo "pack hash" >&2; exit 2; }
[ "$(sha256sum $L/tools/lv05_ctxprobe.py | cut -d" " -f1)" = ec2eaa323428527e6e3498fe63984b13f9bdce7863763a33606dce59d0f182e1 ] || { echo "probe hash" >&2; exit 2; }
export BASALT_QWEN4_PROMPT_WHOLE=1
export BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
B=/var/lib/foxfire/crown/cr11/e-ret-$ENAME-$(basename $GPUQ_JOB_DIR)
rm -rf $B; mkdir -p $B/a
sha256sum $P > $B/pack.sha256; sha256sum $E/bin/basalt > $B/engine.sha256
$SERVE_PY/bin/python3 $L/tools/lv05_ctxprobe.py selftest > $B/selftest.txt 2>&1; st=$?
$SERVE_PY/bin/python3 $L/tools/lv05_ctxprobe.py run --engine $E --serve-py $SERVE_PY --pack $P --decoys 4 --arm "cand=--kv int8" --reasoning low --max-tokens 6000 \
  --out $B/a/32768 --ctx 32768 --seeds 40 --target 25500 --seed-start 0 > $B/a-32768.log 2>&1 || true
chk=$(python3 - $B/a/32768/cand/result.json <<'PY'
import json, sys
try:
    r = json.load(open(sys.argv[1]))
    slots = [g for it in r["items"] for g in it["slots"]]
    ok = len(slots) == 120 and all(g.get("kind") is not None for g in slots) and "kv=int8" in " ".join(r.get("banner", [])[:3])
except Exception:
    ok = False
print("ok" if ok else "bad")
PY
)
cp $B/pack.sha256 $B/engine.sha256 $B/selftest.txt $B/a/32768/cand/result.json $B/a/32768/run.json $GPUQ_JOB_DIR/ 2>/dev/null
if [ $st = 0 ] && [ "$chk" = ok ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
