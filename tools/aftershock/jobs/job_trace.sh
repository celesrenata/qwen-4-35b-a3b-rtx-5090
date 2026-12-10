. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# AS-04 tiered sparse KV research: real QSA selection traces (as-trace = as-up1 + BASALT_QWEN4_QSA_TRACE), prompts of real Basalt
# source files with code-reading questions. Scenarios: t1 solo DFlash2 d8 ~120K; t2 solo native ~120K; t3 solo DFlash2 d8 ~250K;
# t4 six sessions DFlash2 d8 ~40K each. FP32 indexer (the control's).
# Verdict: pass when every scenario's requests finished and its trace holds windows. Analysis runs off the GPU queue (CPU).
export BASALT_QWEN4_PROMPT_WHOLE=1
E=/nix/store/f5lc09fb6qpcnah718r8c1h7d8jd3ihs-basalt-qwen4-as-trace-0.7.2
[ "$(sha256sum $E/bin/basalt | cut -d" " -f1)" = 6c49ee432776a9337ed16a42698029b007a5d7e0afd661a643a3eaa827676a65 ] || { echo hash >&2; exit 2; }
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
B=/var/lib/foxfire/aftershock/trace; rm -rf $B; mkdir -p $B
C=/var/lib/foxfire/aftershock/tracecorpus
R=/var/lib/foxfire/aftershock/trace_run.py
run() { # tag sessions tokens spec max_tokens
  mkdir -p $B/$1
  BASALT_QWEN4_QSA_TRACE=$B/$1/qsa.trace BASALT_QWEN4_QSA_TRACE_MAX=6000 $SERVE_PY/bin/python3 $R --engine $E --serve-py $SERVE_PY --pack $KVP \
    --out $B/$1 --corpus $C --sessions $2 --tokens $3 --spec $4 --max-tokens $5 > $B/$1/stdout 2> $B/$1/stderr || true
}
run t1-d8-120k 1 120000 8 768
run t2-n-120k 1 120000 0 512
run t3-d8-250k 1 250000 8 768
run t4-d8-6x40k 6 40000 8 512
$SERVE_PY/bin/python3 - <<'PY' > $GPUQ_JOB_DIR/verdict
import json
B = "/var/lib/foxfire/aftershock/trace"; ok = True
for t in ("t1-d8-120k", "t2-n-120k", "t3-d8-250k", "t4-d8-6x40k"):
    try:
        r = json.load(open(f"{B}/{t}/run.json")); head = open(f"{B}/{t}/qsa.trace", "rb").read(4)
        ok = ok and len(r["requests"]) > 0 and all(q.get("usage") for q in r["requests"]) and head == b"QTR1"
    except Exception:
        ok = False
print("pass" if ok else "fail")
PY
exit 0
