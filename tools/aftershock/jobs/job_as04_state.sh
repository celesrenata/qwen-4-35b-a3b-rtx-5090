. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# AS-04 state checks (tools/aftershock/state_probe.py: isolation with six prompts read beside decoding slots, reuse/parking,
# cancel, retrieval) on the AS-04 engine with every gate on, DFlash2 depth 8; then the same with the gates off as the paired
# control.  Pass only if each run's own state.json has all_ok true.
export BASALT_QWEN4_PROMPT_WHOLE=1
E=/nix/store/50qhqz1zc56zm04l7mw50lmsi9qjsb8l-basalt-qwen4-as04-0.7.2
[ "$(sha256sum $E/bin/basalt | cut -d" " -f1)" = 6b00b2a8b4581d3a20bc05c8080e78b03ff2dd065d4c741562a39ec57a479cf2 ] || { echo hash >&2; exit 2; }
PACK=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
B=/var/lib/foxfire/aftershock/state4; rm -rf $B; mkdir -p $B
SP="$SERVE_PY/bin/python3 /var/lib/foxfire/aftershock/state_probe.py --engine $E --serve-py $SERVE_PY --pack $PACK --spec 8 --drafter dflash2"
(export BASALT_QWEN4_AS04_TAPROWS=1088 BASALT_QWEN4_AS04_GRAPH_MIB=0 BASALT_QWEN4_AS04_MEMLOG=1; $SP --out $B/gates-on-df8 || true)
(export BASALT_QWEN4_AS04_TAPROWS=1088 BASALT_QWEN4_AS04_GRAPH_MIB=0 BASALT_QWEN4_AS04_MEMLOG=1; $SP --out $B/gates-on-df8-fp8 --extra=--indexer-fp8 || true)
$SP --out $B/gates-off-df8 || true
$SERVE_PY/bin/python3 - <<'PY' > $GPUQ_JOB_DIR/verdict
import json
B = "/var/lib/foxfire/aftershock/state4"
ok = True
for r in ("gates-on-df8", "gates-on-df8-fp8", "gates-off-df8"):
    try: ok = ok and json.load(open(f"{B}/{r}/state.json")).get("all_ok") is True
    except Exception: ok = False
print("pass" if ok else "fail")
PY
exit 0
