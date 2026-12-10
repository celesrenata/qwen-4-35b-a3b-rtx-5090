. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# AS-04 capacity: HAWKEYE FP8 indexer + narrow native verifier, six 262,136-token sessions, EOS replaced by id 248319 so all
# six stay active.  Rows (each its own output dir, for attribution): ctl = the AS-04 engine with every AS-04 gate off
# (must match as-hk), tap = TAPROWS only, gr = GRAPH_MIB only, all = both.  MEMLOG=1 in every row only adds log lines.
# Verdict: pass only if the 'all' row holds, for dflash8 and dflash4, exact == six true, six sessions decoding at once,
# min_expert_slots 10240 and no pool waits.  Verdict comes from capacity_exact.json's own fields.
export BASALT_QWEN4_PROMPT_WHOLE=1
export BASALT_QWEN4_NATIVE_WINDOW_ROWS=1
export BASALT_QWEN4_AS04_MEMLOG=1
E=/nix/store/50qhqz1zc56zm04l7mw50lmsi9qjsb8l-basalt-qwen4-as04-0.7.2
[ "$(sha256sum $E/bin/basalt | cut -d" " -f1)" = 6b00b2a8b4581d3a20bc05c8080e78b03ff2dd065d4c741562a39ec57a479cf2 ] || { echo hash >&2; exit 2; }
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
B=/var/lib/foxfire/aftershock/cap4
run() { # row configs   (the gates come from the environment of the caller)
  OUT=$B/$1; rm -rf $OUT; mkdir -p $OUT
  $SERVE_PY/bin/python3 /var/lib/foxfire/ascend/capacity_exact.py --engine $E --serve-py $SERVE_PY --pack $KVP --prof $PROF \
    --out $OUT --configs $2 --gen 12000 --total 262136 --ctx 262144 --eos-ids 248319 || true
}
D="dflash8-fp8-p16384-t262136,dflash4-fp8-p16384-t262136"
(run ctl spec0-fp8-p16384-t262136,$D)
(export BASALT_QWEN4_AS04_TAPROWS=1088; run tap $D)
(export BASALT_QWEN4_AS04_GRAPH_MIB=0; run gr $D)
(export BASALT_QWEN4_AS04_TAPROWS=1088 BASALT_QWEN4_AS04_GRAPH_MIB=0; run all $D)
$SERVE_PY/bin/python3 - <<'PY' > $GPUQ_JOB_DIR/verdict
import json
B = "/var/lib/foxfire/aftershock/cap4"
summ = {}
for row in ("ctl", "tap", "gr", "all"):
    try:
        d = json.load(open(f"{B}/{row}/capacity_exact.json"))["configs"]
    except Exception as ex:
        summ[row] = str(ex); continue
    summ[row] = {k: {f: v.get(f) for f in ("exact", "max_sessions_decoding_at_once", "min_expert_slots", "pool_waits")} for k, v in d.items()}
json.dump(summ, open(f"{B}/summary.json", "w"), indent=1)
ok = isinstance(summ["all"], dict) and len(summ["all"]) == 2
if ok:
    for v in summ["all"].values():
        ok = ok and v["exact"] == [True] * 6 and v["max_sessions_decoding_at_once"] == 6 and v["min_expert_slots"] == 10240 and v["pool_waits"] == []
print("pass" if ok else "fail")
PY
exit 0
