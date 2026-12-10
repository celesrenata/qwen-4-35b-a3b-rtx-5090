. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# Numerical reference (upstream #2139): the published BF16 reference (jesdga/basalt-quality-v2, qwen4-35b-a3b, assistant file
# sha256 6ad492ae..., checkpoint index sha256 0e83dee4... = Qwen/Qwen4-35B-A3B main) against OUR pack (sha256 713ac2fb..., not the
# upstream pack 82d6bdee...). Step 1: tokenizer compatibility (qref_tokcheck.py). Step 2 only if compatible: the quality suite
# (basalt-bench --quality, top-256 + leftover KLD estimator, assistant rows, 5120 context, spec 0, 2000 bootstrap resamples)
# for c072w (FP32 indexer) and as-hk --indexer-fp8, both --kv nvfp4, rows kept for a paired comparison.
# Verdict: pass when the tokenizer check is compatible and both quality runs produced a result.
export BASALT_QWEN4_PROMPT_WHOLE=1
CW=/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2
HK=/nix/store/axk3slkrb2bvh2pxaxbbbj04g67lmirb-basalt-qwen4-as-hk-0.7.2
[ "$(sha256sum $CW/bin/basalt | cut -d" " -f1)" = 9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5 ] || { echo hash >&2; exit 2; }
[ "$(sha256sum $HK/bin/basalt | cut -d" " -f1)" = 3e3040f9a345fa469a0260ed82845e61fa6b62ce945cf9bc8b260fe68833c702 ] || { echo hash >&2; exit 2; }
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
Q=/var/lib/foxfire/quality/qwen4-35b-a3b
( cd $Q && sha256sum -c SHA256SUMS ) || { echo "reference hash" >&2; exit 2; }
B=/var/lib/foxfire/aftershock/qref; rm -rf $B; mkdir -p $B/serve/home
HOME=$B/serve/home $CW/bin/basalt serve $KVP --python $SERVE_PY/bin/python3 --port 18499 --max-context 34000 --max-running 1 --spec 0 --kv nvfp4 --greedy --gpu 0 > $B/serve/server.out 2>&1 &
SP=$!
for i in $(seq 1 600); do curl -s -m3 http://127.0.0.1:18499/v1/models | grep -q '"loaded"' && break; sleep 1; done
$SERVE_PY/bin/python3 /var/lib/foxfire/aftershock/qref_tokcheck.py --ref $Q/ref_qwen4_35b_assistant.safetensors --corpus $Q/corpus.jsonl --url http://127.0.0.1:18499 --out $B/tokcheck.json
kill -INT $SP; wait $SP
compat=$($SERVE_PY/bin/python3 -c "import json; print(int(json.load(open('$B/tokcheck.json'))['compatible']))" 2>/dev/null || echo 0)
if [ "$compat" = 1 ]; then
  for arm in cw-fp32 hk-fp8; do
    E=$CW; X=""; [ $arm = hk-fp8 ] && { E=$HK; X="--indexer-fp8"; }
    mkdir -p $B/$arm/home
    HOME=$B/$arm/home $E/bin/basalt-bench --model $KVP --quality $Q/ref_qwen4_35b_assistant.safetensors --quality-role assistant --quality-max-context 5120 \
      --quality-boot 2000 --logs $B/$arm/logs -o json -- --kv nvfp4 --spec 0 --max-context 5120 $X > $B/$arm/result.json 2> $B/$arm/stderr || true
  done
fi
$SERVE_PY/bin/python3 - <<'PY' > $GPUQ_JOB_DIR/verdict
import json
B = "/var/lib/foxfire/aftershock/qref"
try:
    ok = json.load(open(f"{B}/tokcheck.json"))["compatible"]
    for arm in ("cw-fp32", "hk-fp8"):
        r = json.load(open(f"{B}/{arm}/result.json"))
        ok = ok and "kld_mean" in json.dumps(r)
except Exception:
    ok = False
print("pass" if ok else "fail")
PY
exit 0
