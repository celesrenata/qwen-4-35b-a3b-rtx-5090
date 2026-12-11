. /var/lib/foxfire/nw01/scripts/env_nw01.sh
chk() { [ "$(sha256sum $1/bin/basalt | cut -d" " -f1)" = $2 ] || { echo "hash $1" >&2; exit 2; }; }
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
L=/var/lib/foxfire/leviathan/lv05
PY312=/nix/store/4dr4iyc0j48m4f899afvjrdg39fld7sp-python3-3.12.16-env/bin/python3
# LV-05 BF16-referenced check at long context: basalt-bench --quality against the stored BF16 reference (assistant rows, #2139's settings but --quality-max-context 34000
# so the corpus's seven conversations of 8.5K to 32K tokens run) for FP32 and --indexer-fp8 on the same engine.  Same estimator for both arms; no comparison with
# other estimators.  Verdict: pass when both arms produced a result with the quality block ran=true.
E=/nix/store/7yi0zzqvnbqyqcbnhn8z6hsjzn885gpq-basalt-qwen4-as06-f-0.7.2
chk $E dcf154e893d83193d1327252237d97392bad4ccd2055e0b9dd3a441086f3c619
Q=/var/lib/foxfire/quality/qwen4-35b-a3b
( cd $Q && sha256sum -c SHA256SUMS ) || { echo "reference hash" >&2; exit 2; }
B=$L/qref34k; rm -rf $B; mkdir -p $B
for arm in fp32 fp8; do
  X=""; [ $arm = fp8 ] && X="--indexer-fp8"
  mkdir -p $B/$arm/home
  HOME=$B/$arm/home $E/bin/basalt-bench --model $KVP --quality $Q/ref_qwen4_35b_assistant.safetensors --quality-role assistant --quality-max-context 34000 \
    --quality-boot 2000 --logs $B/$arm/logs -o json -- --kv nvfp4 --spec 0 --max-context 34000 $X > $B/$arm/result.json 2> $B/$arm/stderr || true
done
$SERVE_PY/bin/python3 - <<'PY' > $GPUQ_JOB_DIR/verdict
import json
B = "/var/lib/foxfire/leviathan/lv05/qref34k"
try:
    ok = all(json.load(open(f"{B}/{a}/result.json"))["quality"]["ran"] for a in ("fp32", "fp8"))
except Exception:
    ok = False
print("pass" if ok else "fail")
PY
exit 0
