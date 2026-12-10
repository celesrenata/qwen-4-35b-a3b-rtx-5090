. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# AS-01 capacity rerun: EOS ids replaced by an id the model never emits (248319), so all six
# sessions stay active to 262,136 tokens. The first run (as01-cap) let some sessions end on
# their own EOS, so its 'exact' flags were partly false.
# Verdict: pass only if HAWKEYE FP8 + narrow verifier, native spec0, holds six exact 262,136-token
# sessions decoding at once, with min_expert_slots 10240 and no pool waits. DFlash2 rows are
# measurements (AS-04 input), not part of the verdict.
export BASALT_QWEN4_PROMPT_WHOLE=1
E=/nix/store/axk3slkrb2bvh2pxaxbbbj04g67lmirb-basalt-qwen4-as-hk-0.7.2
[ "$(sha256sum $E/bin/basalt | cut -d" " -f1)" = 3e3040f9a345fa469a0260ed82845e61fa6b62ce945cf9bc8b260fe68833c702 ] || { echo hash >&2; exit 2; }
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
run() { # out nwr configs
  OUT=/var/lib/foxfire/aftershock/cap2/$1; rm -rf $OUT; mkdir -p $OUT
  BASALT_QWEN4_NATIVE_WINDOW_ROWS=$2 $SERVE_PY/bin/python3 /var/lib/foxfire/ascend/capacity_exact.py --engine $E --serve-py $SERVE_PY --pack $KVP --prof $PROF \
    --out $OUT --configs $3 --gen 12000 --total 262136 --ctx 262144 --eos-ids 248319
}
run hk-fp8-nwr 1 spec0-fp8-p16384-t262136,dflash8-fp8-p16384-t262136,dflash4-fp8-p16384-t262136
run hk-fp8 0 spec0-fp8-p16384-t262136
$SERVE_PY/bin/python3 - <<'EOF' > $GPUQ_JOB_DIR/verdict
import json
d = json.load(open("/var/lib/foxfire/aftershock/cap2/hk-fp8-nwr/capacity_exact.json"))["configs"]["spec0-fp8-p16384-t262136"]
ok = (d.get("exact") == [True] * 6 and d.get("max_sessions_decoding_at_once") == 6
      and d.get("min_expert_slots") == 10240 and d.get("pool_waits") == [])
print("pass" if ok else "fail")
EOF
exit 0
