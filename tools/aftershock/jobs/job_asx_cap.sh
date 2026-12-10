. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# AS-01/AS-04 capacity confirmation with every session forced to its length limit: capacity_exact.py --ban-eos sends
# logit_bias -100 on <|im_end|> (248046) and <|endoftext|> (248044). The earlier runs could not force this: the serve layer
# ends replies on the chat template's stop tokens whatever --eos-ids says, so some sessions ended early.
# Verdict: pass only if (a) as-hk FP8 + narrow verifier native and (b) AS-04 engine 3, four gates, reserve 128, dflash8 and dflash4,
# each have exact == six true, six decoding at once, min_expert_slots 10240, no pool waits. Row (c) (gates, default reserve) is a measurement.
export BASALT_QWEN4_PROMPT_WHOLE=1
export BASALT_QWEN4_NATIVE_WINDOW_ROWS=1
HK=/nix/store/axk3slkrb2bvh2pxaxbbbj04g67lmirb-basalt-qwen4-as-hk-0.7.2
E4=/nix/store/a28a987wqbh3s6m609a4cnnxlkcwak1d-basalt-qwen4-as04-0.7.2
[ "$(sha256sum $HK/bin/basalt | cut -d" " -f1)" = 3e3040f9a345fa469a0260ed82845e61fa6b62ce945cf9bc8b260fe68833c702 ] || { echo hash >&2; exit 2; }
[ "$(sha256sum $E4/bin/basalt | cut -d" " -f1)" = 102da19f1467cd9dd3ad4cdb87a8a9c47a08c99b20145c6700e96b33d0e963eb ] || { echo hash >&2; exit 2; }
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
B=/var/lib/foxfire/aftershock/capx; rm -rf $B; mkdir -p $B
run() { # tag engine configs
  mkdir -p $B/$1
  $SERVE_PY/bin/python3 /var/lib/foxfire/ascend/capacity_exact.py --engine $2 --serve-py $SERVE_PY --pack $KVP --prof $PROF \
    --out $B/$1 --configs $3 --gen 12000 --total 262136 --ctx 262144 --ban-eos || true
}
run a-hk-native $HK spec0-fp8-p16384-t262136
G="BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0"
(export $G; run b-as04-r128 $E4 dflash8-fp8-p16384-t262136-r128,dflash4-fp8-p16384-t262136-r128)
(export $G; run c-as04-r700 $E4 dflash8-fp8-p16384-t262136)
$SERVE_PY/bin/python3 - <<'PY' > $GPUQ_JOB_DIR/verdict
import json, glob
B = "/var/lib/foxfire/aftershock/capx"; summ = {}
for f in sorted(glob.glob(f"{B}/*/capacity_exact.json")):
    for cfg, v in json.load(open(f))["configs"].items():
        summ[f.split("/")[-2] + "/" + cfg] = {x: v.get(x) for x in ("exact", "max_sessions_decoding_at_once", "min_expert_slots", "pool_waits")} | {"peak_mib": (v.get("smi") or {}).get("peak_mib")}
json.dump(summ, open(f"{B}/summary.json", "w"), indent=1)
good = lambda a: a is not None and a["exact"] == [True] * 6 and a["max_sessions_decoding_at_once"] == 6 and a["min_expert_slots"] == 10240 and a["pool_waits"] == []
need = ["a-hk-native/spec0-fp8-p16384-t262136", "b-as04-r128/dflash8-fp8-p16384-t262136-r128", "b-as04-r128/dflash4-fp8-p16384-t262136-r128"]
print("pass" if all(good(summ.get(k)) for k in need) else "fail")
PY
exit 0
