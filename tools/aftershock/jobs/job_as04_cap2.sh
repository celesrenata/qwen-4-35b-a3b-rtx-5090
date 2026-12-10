. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# AS-04 capacity, second engine (gates GRAPH_MIB, LANE1_WS, SPEC_ROWS, MEMLOG).  HAWKEYE FP8 indexer + narrow native verifier,
# six 262,136-token sessions, EOS replaced by 248319.  The Python server still ends a reply on the chat template's stop
# texts, so a session can end early (finish_reason stop, exact false); such a run is repeated once into attempt2 and both
# attempts are kept.  Rows: ctl (gates off: must match as-hk), lws (LANE1_WS), srow (SPEC_ROWS), all (the three gates),
# all-r256 / all-r128 (the three gates and --vram-reserve-mib 256 / 128 through the config suffix -r).
# Verdict: pass only if row 'all' (default reserve) has, for dflash8 and dflash4, an attempt with exact == six true,
# max_sessions_decoding_at_once 6, min_expert_slots 10240 and pool_waits []; read from capacity_exact.json.
export BASALT_QWEN4_PROMPT_WHOLE=1
export BASALT_QWEN4_NATIVE_WINDOW_ROWS=1
export BASALT_QWEN4_AS04_MEMLOG=1
E=/nix/store/gnhjx0z6wacn8sbiyfwyqf99qxhs5ga2-basalt-qwen4-as04-0.7.2
[ "$(sha256sum $E/bin/basalt | cut -d" " -f1)" = f316df29dc23d6f2fb03c92d8f32ad1e93113076daef9e79e5176ff7ef622aa1 ] || { echo hash >&2; exit 2; }
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
B=/var/lib/foxfire/aftershock/cap5
rm -rf $B; mkdir -p $B
one() { # row config attempt
  OUT=$B/$1/$3; mkdir -p $OUT
  $SERVE_PY/bin/python3 /var/lib/foxfire/ascend/capacity_exact.py --engine $E --serve-py $SERVE_PY --pack $KVP --prof $PROF \
    --out $OUT --configs $2 --gen 12000 --total 262136 --ctx 262144 --eos-ids 248319 || true
}
exact() { # row config attempt -> 0 when all six exact
  $SERVE_PY/bin/python3 -c "import json,sys; d=json.load(open('$B/$1/$3/capacity_exact.json'))['configs']['$2']; sys.exit(0 if d.get('exact')==[True]*6 else 1)" 2>/dev/null
}
run() { # row configs...
  r=$1; shift
  for c in "$@"; do one $r $c a1; exact $r $c a1 || one $r $c a2; done
}
D8=dflash8-fp8-p16384-t262136; D4=dflash4-fp8-p16384-t262136
(run ctl $D8 $D4)
(export BASALT_QWEN4_AS04_LANE1_WS=1; run lws $D8)
(export BASALT_QWEN4_AS04_SPEC_ROWS=1; run srow $D4)
G="BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0"
(export $G; run all $D8 $D4)
(export $G; run all-r256 $D8-r256 $D4-r256)
(export $G; run all-r128 $D8-r128 $D4-r128)
$SERVE_PY/bin/python3 - <<'PY' > $GPUQ_JOB_DIR/verdict
import json, glob, os
B = "/var/lib/foxfire/aftershock/cap5"
summ = {}
for f in sorted(glob.glob(f"{B}/*/*/capacity_exact.json")):
    row, att = f.split("/")[-3], f.split("/")[-2]
    for k, v in json.load(open(f))["configs"].items():
        summ.setdefault(row, {}).setdefault(k, {})[att] = {x: v.get(x) for x in ("exact", "max_sessions_decoding_at_once", "min_expert_slots", "pool_waits", "idle_to_ram")} | {"peak_mib": (v.get("smi") or {}).get("peak_mib")}
json.dump(summ, open(f"{B}/summary.json", "w"), indent=1)
def good(a):
    return a["exact"] == [True] * 6 and a["max_sessions_decoding_at_once"] == 6 and a["min_expert_slots"] == 10240 and a["pool_waits"] == []
ok = all(any(good(a) for a in summ.get("all", {}).get(c, {}).values()) for c in ("dflash8-fp8-p16384-t262136", "dflash4-fp8-p16384-t262136"))
print("pass" if ok else "fail")
PY
exit 0
