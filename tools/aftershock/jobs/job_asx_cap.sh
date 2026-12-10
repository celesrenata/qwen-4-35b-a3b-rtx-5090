. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# AS-01/AS-04 capacity confirmation. The serve layer ends replies on the chat template's stop tokens whatever --eos-ids says,
# and refuses logit_bias beside other slots (asx-cap attempt 1: HTTP 400 on every session), so a session can still end early.
# Each config is repeated (at most four attempts) until one attempt has six exact sessions; every attempt is kept.
# Verdict: pass only if (a) as-hk FP8 + narrow verifier native and (b) AS-04 engine 3, four gates, reserve 128, dflash8 and dflash4,
# each have exact == six true, six decoding at once, min_expert_slots 10240, no pool waits. Row (c) (gates, default reserve) is a measurement.
export BASALT_QWEN4_PROMPT_WHOLE=1
export BASALT_QWEN4_NATIVE_WINDOW_ROWS=1
HK=/nix/store/axk3slkrb2bvh2pxaxbbbj04g67lmirb-basalt-qwen4-as-hk-0.7.2
E4=/nix/store/a28a987wqbh3s6m609a4cnnxlkcwak1d-basalt-qwen4-as04-0.7.2
[ "$(sha256sum $HK/bin/basalt | cut -d" " -f1)" = 3e3040f9a345fa469a0260ed82845e61fa6b62ce945cf9bc8b260fe68833c702 ] || { echo hash >&2; exit 2; }
[ "$(sha256sum $E4/bin/basalt | cut -d" " -f1)" = 102da19f1467cd9dd3ad4cdb87a8a9c47a08c99b20145c6700e96b33d0e963eb ] || { echo hash >&2; exit 2; }
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
B=/var/lib/foxfire/aftershock/capx2; rm -rf $B; mkdir -p $B
run() { # tag engine config: attempts a1..a4 until six exact
  for at in a1 a2 a3 a4; do
    mkdir -p $B/$1/$at
    $SERVE_PY/bin/python3 /var/lib/foxfire/ascend/capacity_exact.py --engine $2 --serve-py $SERVE_PY --pack $KVP --prof $PROF \
      --out $B/$1/$at --configs $3 --gen 12000 --total 262136 --ctx 262144 || true
    $SERVE_PY/bin/python3 -c "import json,sys; d=json.load(open('$B/$1/$at/capacity_exact.json'))['configs']['$3']; sys.exit(0 if d.get('exact')==[True]*6 else 1)" 2>/dev/null && break
  done
}
run a-hk-native $HK spec0-fp8-p16384-t262136
G="BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0"
(export $G; run b-as04-r128-d8 $E4 dflash8-fp8-p16384-t262136-r128)
(export $G; run b-as04-r128-d4 $E4 dflash4-fp8-p16384-t262136-r128)
(export $G; run c-as04-r700 $E4 dflash8-fp8-p16384-t262136)
$SERVE_PY/bin/python3 - <<'PY' > $GPUQ_JOB_DIR/verdict
import json, glob
B = "/var/lib/foxfire/aftershock/capx2"; summ = {}
for f in sorted(glob.glob(f"{B}/*/*/capacity_exact.json")):
    for cfg, v in json.load(open(f))["configs"].items():
        summ["/".join(f.split("/")[-3:-1]) + "/" + cfg] = {x: v.get(x) for x in ("exact", "max_sessions_decoding_at_once", "min_expert_slots", "pool_waits")} | {"peak_mib": (v.get("smi") or {}).get("peak_mib")}
json.dump(summ, open(f"{B}/summary.json", "w"), indent=1)
good = lambda a: a is not None and a["exact"] == [True] * 6 and a["max_sessions_decoding_at_once"] == 6 and a["min_expert_slots"] == 10240 and a["pool_waits"] == []
need = ["a-hk-native", "b-as04-r128-d8", "b-as04-r128-d4"]
print("pass" if all(any(good(v) for k, v in summ.items() if k.startswith(t + "/")) for t in need) else "fail")
PY
exit 0
