. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# AS-04 capacity, third engine (gates GRAPH_MIB, LANE1_WS, LANE1_VMM, SPEC_ROWS, MEMLOG).  HAWKEYE FP8 indexer + narrow
# native verifier, six 262,136-token sessions, EOS replaced by 248319.  Each config runs in its own directory
# ($B/<row>/<config>/<attempt>, fixing cap2's shared capacity_exact.json); a run whose six sessions are not all exact
# (the Python server ends a reply on the template's stop text) is repeated once.  Rows: ctl (gates off), vmm (LANE1_VMM
# only), all (the four gates, default 700 MiB reserve), all-r256 and all-r128 (the four gates, --vram-reserve-mib 256 /
# 128 through the config suffix -r; the r128 configs run twice whatever the first result, for repeatability).
# Verdict (the task's literal criterion, default flags): pass only if row 'all' has, for dflash8 and dflash4, an attempt
# with exact == six true, max_sessions_decoding_at_once 6, min_expert_slots 10240 and pool_waits [].
export BASALT_QWEN4_PROMPT_WHOLE=1
export BASALT_QWEN4_NATIVE_WINDOW_ROWS=1
export BASALT_QWEN4_AS04_MEMLOG=1
E=/nix/store/a28a987wqbh3s6m609a4cnnxlkcwak1d-basalt-qwen4-as04-0.7.2
[ "$(sha256sum $E/bin/basalt | cut -d" " -f1)" = 102da19f1467cd9dd3ad4cdb87a8a9c47a08c99b20145c6700e96b33d0e963eb ] || { echo hash >&2; exit 2; }
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
B=/var/lib/foxfire/aftershock/cap6
rm -rf $B; mkdir -p $B
one() { # row config attempt
  OUT=$B/$1/$2/$3; mkdir -p $OUT
  $SERVE_PY/bin/python3 /var/lib/foxfire/ascend/capacity_exact.py --engine $E --serve-py $SERVE_PY --pack $KVP --prof $PROF \
    --out $OUT --configs $2 --gen 12000 --total 262136 --ctx 262144 --eos-ids 248319 || true
}
exact() { # row config attempt -> 0 when all six exact
  $SERVE_PY/bin/python3 -c "import json,sys; d=json.load(open('$B/$1/$2/$3/capacity_exact.json'))['configs']['$2']; sys.exit(0 if d.get('exact')==[True]*6 else 1)" 2>/dev/null
}
run() { # row configs...
  r=$1; shift
  for c in "$@"; do one $r $c a1; exact $r $c a1 || one $r $c a2; done
}
twice() { r=$1; shift; for c in "$@"; do one $r $c a1; one $r $c a2; done; }
D8=dflash8-fp8-p16384-t262136; D4=dflash4-fp8-p16384-t262136
G="BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0"
(export $G; run all $D8 $D4)
(export $G; twice all-r128 $D8-r128 $D4-r128)
(export $G; run all-r256 $D8-r256 $D4-r256)
(export BASALT_QWEN4_AS04_LANE1_VMM=1; run vmm $D8)
(run ctl $D8)
$SERVE_PY/bin/python3 - <<'PY' > $GPUQ_JOB_DIR/verdict
import json, glob
B = "/var/lib/foxfire/aftershock/cap6"
summ = {}
for f in sorted(glob.glob(f"{B}/*/*/*/capacity_exact.json")):
    row, cfg, att = f.split("/")[-4:-1]
    v = json.load(open(f))["configs"][cfg]
    summ.setdefault(row, {}).setdefault(cfg, {})[att] = {x: v.get(x) for x in ("exact", "max_sessions_decoding_at_once", "min_expert_slots", "pool_waits", "idle_to_ram")} | {"peak_mib": (v.get("smi") or {}).get("peak_mib")}
json.dump(summ, open(f"{B}/summary.json", "w"), indent=1)
def good(a):
    return a["exact"] == [True] * 6 and a["max_sessions_decoding_at_once"] == 6 and a["min_expert_slots"] == 10240 and a["pool_waits"] == []
ok = all(any(good(a) for a in summ.get("all", {}).get(c, {}).values()) for c in ("dflash8-fp8-p16384-t262136", "dflash4-fp8-p16384-t262136"))
print("pass" if ok else "fail")
PY
exit 0
