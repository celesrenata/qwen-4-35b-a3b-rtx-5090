. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# AS-01: passkey retrieval at ~258K prompt tokens (262144 context), five depths x two passkeys, native, one session.
# Arms: c072w FP32 (control), as-hk FP32, as-hk FP8 (our original selection budget), INTEGRATED FP8.
# Verdict: pass when both FP32 arms retrieve every needle (the harness can retrieve); the FP8 counts are the measurement.
export BASALT_QWEN4_PROMPT_WHOLE=1
CW=/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2
HK=/nix/store/axk3slkrb2bvh2pxaxbbbj04g67lmirb-basalt-qwen4-as-hk-0.7.2
IN=/nix/store/6inkjaawc0b8m87fh6s1w7ck49wjq5il-basalt-qwen4-integrated-0.7.0
[ "$(sha256sum $CW/bin/basalt | cut -d" " -f1)" = 9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5 ] || { echo hash >&2; exit 2; }
[ "$(sha256sum $HK/bin/basalt | cut -d" " -f1)" = 3e3040f9a345fa469a0260ed82845e61fa6b62ce945cf9bc8b260fe68833c702 ] || { echo hash >&2; exit 2; }
[ "$(sha256sum $IN/bin/basalt | cut -d" " -f1)" = 430c86247ef03fe404245e8d183da8b896ad50b2216ab85f296717ed0ae1df9c ] || { echo hash >&2; exit 2; }
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
B=/var/lib/foxfire/aftershock/needle; rm -rf $B; mkdir -p $B
P=/var/lib/foxfire/aftershock/needle_probe.py
$SERVE_PY/bin/python3 $P --engine $CW --serve-py $SERVE_PY --pack $KVP --out $B/cw-fp32
$SERVE_PY/bin/python3 $P --engine $HK --serve-py $SERVE_PY --pack $KVP --out $B/hk-fp32
$SERVE_PY/bin/python3 $P --engine $HK --serve-py $SERVE_PY --pack $KVP --out $B/hk-fp8 --extra=--indexer-fp8
$SERVE_PY/bin/python3 $P --engine $IN --serve-py $SERVE_PY --pack $KVP --out $B/int-fp8 --extra=--indexer-fp8
$SERVE_PY/bin/python3 - <<'PY' > $GPUQ_JOB_DIR/verdict
import json
B = "/var/lib/foxfire/aftershock/needle"
def get(t):
    try: return json.load(open(f"{B}/{t}/needle.json"))
    except Exception: return None
ok = all((r := get(t)) and r.get("total", 0) >= 10 and r["passed"] == r["total"] for t in ("cw-fp32", "hk-fp32"))
print("pass" if ok else "fail")
PY
exit 0
