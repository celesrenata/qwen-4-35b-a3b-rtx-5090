. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# AS-04 state checks, third engine (adds LANE1_VMM) (tools/aftershock/state_probe.py: isolation of six prompts read beside decoding slots,
# reuse/parking, cancel, retrieval).  Gates on (LANE1_WS, LANE1_VMM, SPEC_ROWS, GRAPH_MIB=0): DFlash2 depth 8 FP32 and FP8 indexer,
# depth 4 FP8; gates off: depth 8 FP32 (the paired control on the same binary).  Each run's own state.json all_ok decides;
# the verdict passes only if every gates-on run's checks equal the gates-off run's checks (a check that fails with the gates
# off as on c072w, see as01-state2, fails the same way with them on) and isolation, cancel and retrieval are ok in all.
export BASALT_QWEN4_PROMPT_WHOLE=1
E=/nix/store/a28a987wqbh3s6m609a4cnnxlkcwak1d-basalt-qwen4-as04-0.7.2
[ "$(sha256sum $E/bin/basalt | cut -d" " -f1)" = 102da19f1467cd9dd3ad4cdb87a8a9c47a08c99b20145c6700e96b33d0e963eb ] || { echo hash >&2; exit 2; }
PACK=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
B=/var/lib/foxfire/aftershock/state6; rm -rf $B; mkdir -p $B
SP="$SERVE_PY/bin/python3 /var/lib/foxfire/aftershock/state_probe.py --engine $E --serve-py $SERVE_PY --pack $PACK --drafter dflash2"
G="BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0 BASALT_QWEN4_AS04_MEMLOG=1"
(export $G; $SP --spec 8 --out $B/on-df8 || true)
(export $G; $SP --spec 8 --out $B/on-df8-fp8 --extra=--indexer-fp8 || true)
(export $G; $SP --spec 4 --out $B/on-df4-fp8 --extra=--indexer-fp8 || true)
$SP --spec 8 --out $B/off-df8 || true
$SERVE_PY/bin/python3 - <<'PY' > $GPUQ_JOB_DIR/verdict
import json
B = "/var/lib/foxfire/aftershock/state6"
try:
    r = {n: json.load(open(f"{B}/{n}/state.json"))["checks"] for n in ("on-df8", "on-df8-fp8", "on-df4-fp8", "off-df8")}
    ok = all(r[n][k]["ok"] for n in r for k in ("isolation", "cancel", "retrieval"))
    ok = ok and all(r[n]["reuse"]["ok"] == r["off-df8"]["reuse"]["ok"] for n in r)
    ok = ok and all(r[n]["reuse"].get("cached_tokens", 0) > 0 for n in r)
except Exception:
    ok = False
print("pass" if ok else "fail")
PY
exit 0
