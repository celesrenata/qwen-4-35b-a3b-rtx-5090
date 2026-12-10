. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# AS-04 capacity, third engine, repeat of the reduced-reserve rows.  as04-cap3 reached min_expert_slots 10240 with the four
# gates at --vram-reserve-mib 128 (dflash8 and dflash4, two attempts each) and 256 (dflash4), but in each of those attempts
# at least one session ended on the chat template's stop text, so 'exact' was not six true.  This job repeats them until
# an attempt has six exact sessions (at most four attempts a config), each in its own directory.
# Verdict: pass only if all-r128 has, for dflash8 and dflash4, an attempt with exact == six true,
# max_sessions_decoding_at_once 6, min_expert_slots 10240 and pool_waits []; all-r256 rows are measurements.
export BASALT_QWEN4_PROMPT_WHOLE=1
export BASALT_QWEN4_NATIVE_WINDOW_ROWS=1
export BASALT_QWEN4_AS04_MEMLOG=1
E=/nix/store/a28a987wqbh3s6m609a4cnnxlkcwak1d-basalt-qwen4-as04-0.7.2
[ "$(sha256sum $E/bin/basalt | cut -d" " -f1)" = 102da19f1467cd9dd3ad4cdb87a8a9c47a08c99b20145c6700e96b33d0e963eb ] || { echo hash >&2; exit 2; }
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
B=/var/lib/foxfire/aftershock/cap7
rm -rf $B; mkdir -p $B
one() { # row config attempt
  OUT=$B/$1/$2/$3; mkdir -p $OUT
  $SERVE_PY/bin/python3 /var/lib/foxfire/ascend/capacity_exact.py --engine $E --serve-py $SERVE_PY --pack $KVP --prof $PROF \
    --out $OUT --configs $2 --gen 12000 --total 262136 --ctx 262144 --eos-ids 248319 || true
}
exact() { # row config attempt -> 0 when all six exact
  $SERVE_PY/bin/python3 -c "import json,sys; d=json.load(open('$B/$1/$2/$3/capacity_exact.json'))['configs']['$2']; sys.exit(0 if d.get('exact')==[True]*6 else 1)" 2>/dev/null
}
upto4() { # row configs...: attempts a1..a4 until one has six exact sessions
  r=$1; shift
  for c in "$@"; do for a in a1 a2 a3 a4; do one $r $c $a; exact $r $c $a && break; done; done
}
D8=dflash8-fp8-p16384-t262136; D4=dflash4-fp8-p16384-t262136
G="BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0"
(export $G; upto4 all-r128 $D8-r128 $D4-r128)
(export $G; upto4 all-r256 $D4-r256)
$SERVE_PY/bin/python3 - <<'PY' > $GPUQ_JOB_DIR/verdict
import json, glob
B = "/var/lib/foxfire/aftershock/cap7"
summ = {}
for f in sorted(glob.glob(f"{B}/*/*/*/capacity_exact.json")):
    row, cfg, att = f.split("/")[-4:-1]
    v = json.load(open(f))["configs"][cfg]
    summ.setdefault(row, {}).setdefault(cfg, {})[att] = {x: v.get(x) for x in ("exact", "max_sessions_decoding_at_once", "min_expert_slots", "pool_waits", "idle_to_ram")} | {"peak_mib": (v.get("smi") or {}).get("peak_mib")}
json.dump(summ, open(f"{B}/summary.json", "w"), indent=1)
def good(a):
    return a["exact"] == [True] * 6 and a["max_sessions_decoding_at_once"] == 6 and a["min_expert_slots"] == 10240 and a["pool_waits"] == []
ok = all(any(good(a) for a in summ.get("all-r128", {}).get(c, {}).values()) for c in ("dflash8-fp8-p16384-t262136-r128", "dflash4-fp8-p16384-t262136-r128"))
print("pass" if ok else "fail")
PY
exit 0
