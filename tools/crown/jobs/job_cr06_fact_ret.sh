. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# CROWN CR-06 factorial, retrieval part: the 32K reasoning-enabled retrieval slots of E4 (lv05_ctx_think2 seeds 0-39 start 0, lv05_ctx_think3 seeds 2000-2079 start 2000: 120 seeds, 360 slots)
# on four cells: pack (R0-rebuild = R0, R0-dense-q8 = dense Q8_0) x KV (nvfp4, int8), crown-acc engine, FP32 indexer (no --indexer-fp8), the current lv05_ctxprobe.py (sha256 pinned, as in
# job_cr06_e4_ref.sh), decoys 4, reasoning low, 6000 tokens, target 25500, the E4 AS-06 environment. The two diagonal cells (R0 x nvfp4, dense x int8) run a second time; when either repeat
# differs from its first run on any slot (ok flag or prompt tokens), the other two cells are repeated too. The int8 arm is `--arm "cand=--kv int8"` exactly as job_t3_e4.sh; the nvfp4
# arm adds no flag (the probe's own --kv nvfp4). Analysis is done afterwards by tools/crown/cr06_factorial.py. Verdict `pass` when the probe selftest passes, every run wrote a
# result.json with 40 and 80 items of 3 slots, each banner shows the intended kv= and no server command has --indexer-fp8, and the repeat rule above was followed. The counts are the measurement.
chk() { [ "$(sha256sum $1/bin/basalt | cut -d" " -f1)" = $2 ] || { echo "hash $1" >&2; exit 2; }; }
L=/var/lib/foxfire/leviathan/lv05
E=/nix/store/2mxa4ap29azwamwsimn80a1ksfgc27dd-basalt-qwen4-crown-acc-0.7.2
R0=/var/lib/foxfire/packs-candidates/crown-acc/R0-rebuild.basalt
DQ=/var/lib/foxfire/packs-candidates/crown-acc/R0-dense-q8.basalt
chk $E b70a27b4c71e6c9ff1ea565497cd9a82e50a28f9b08e0ae18ca88e60bc4bb5b1
case $(sha256sum $R0 | cut -d" " -f1) in ae9c41c0*) ;; *) echo "R0 pack hash" >&2; exit 2;; esac
[ "$(sha256sum $DQ | cut -d" " -f1)" = def0a9161a3766cfaf92e0ccdc69d4c8b02c78b4438d3c3912bc11ddde0389c8 ] || { echo "dense pack hash" >&2; exit 2; }
[ "$(sha256sum $L/tools/lv05_ctxprobe.py | cut -d" " -f1)" = ec2eaa323428527e6e3498fe63984b13f9bdce7863763a33606dce59d0f182e1 ] || { echo "probe hash" >&2; exit 2; }
export BASALT_QWEN4_PROMPT_WHOLE=1
export BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
B=/var/lib/foxfire/crown/cr06/fact-ret/$(basename $GPUQ_JOB_DIR); rm -rf $B; mkdir -p $B
sha256sum $R0 $DQ $E/bin/basalt $L/tools/lv05_ctxprobe.py > $B/hashes.sha256
$SERVE_PY/bin/python3 $L/tools/lv05_ctxprobe.py selftest > $B/selftest.txt 2>&1; st=$?
run() {   # $1 cell-run name, $2 pack, $3 kv; part a = seeds 0-39, part b = seeds 2000-2079
  local arm="cand"; [ $3 = int8 ] && arm="cand=--kv int8"
  $SERVE_PY/bin/python3 $L/tools/lv05_ctxprobe.py run --engine $E --serve-py $SERVE_PY --pack $2 --decoys 4 --arm "$arm" --reasoning low --max-tokens 6000 \
    --out $B/$1/a/32768 --ctx 32768 --seeds 40 --target 25500 --seed-start 0 > $B/$1-a.log 2>&1 || true
  $SERVE_PY/bin/python3 $L/tools/lv05_ctxprobe.py run --engine $E --serve-py $SERVE_PY --pack $2 --decoys 4 --arm "$arm" --reasoning low --max-tokens 6000 \
    --out $B/$1/b/32768 --ctx 32768 --seeds 80 --target 25500 --seed-start 2000 > $B/$1-b.log 2>&1 || true
}
same() {  # $1 $2 run names: 0 when every slot (ok, prompt tokens) of the two runs is identical
  python3 - $B/$1 $B/$2 <<'PY'
import json, pathlib, sys
def rows(r):
    o = {}
    for part in "ab":
        f = pathlib.Path(r) / part / "32768" / "cand" / "result.json"
        for it in json.load(open(f))["items"]:
            for g in it["slots"]: o[(part, it["seed"], g["name"])] = (bool(g["ok"]), it["prompt_tokens"])
    return o
a, b = rows(sys.argv[1]), rows(sys.argv[2])
d = [k for k in set(a) | set(b) if a.get(k) != b.get(k)]
print(sys.argv[1], "vs", sys.argv[2], len(a), len(b), "differing slots", len(d))
sys.exit(1 if d or not a else 0)
PY
}
run R0-nvfp4-1 $R0 nvfp4; run D-int8-1 $DQ int8; run R0-int8-1 $R0 int8; run D-nvfp4-1 $DQ nvfp4
run R0-nvfp4-2 $R0 nvfp4; run D-int8-2 $DQ int8
rep=0
same R0-nvfp4-1 R0-nvfp4-2 | tee -a $B/repeat.txt || rep=1
same D-int8-1 D-int8-2 | tee -a $B/repeat.txt || rep=1
if [ $rep = 1 ]; then run R0-int8-2 $R0 int8; run D-nvfp4-2 $DQ nvfp4; same R0-int8-1 R0-int8-2 | tee -a $B/repeat.txt; same D-nvfp4-1 D-nvfp4-2 | tee -a $B/repeat.txt; fi
echo "diagonal repeat differed: $rep" | tee -a $B/repeat.txt
python3 - "$B" $st $rep > $GPUQ_JOB_DIR/verdict <<'PY'
import json, pathlib, sys
b, st, rep = pathlib.Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
ok = st == 0
want = {"R0-nvfp4": "nvfp4", "D-int8": "int8"}
if rep: want.update({"R0-int8": "int8", "D-nvfp4": "nvfp4"})
cells = {"R0-nvfp4-1": "nvfp4", "D-int8-1": "int8", "R0-int8-1": "int8", "D-nvfp4-1": "nvfp4"}
cells.update({f"{k}-2": v for k, v in want.items()})
for name, kv in cells.items():
    for part, n in (("a", 40), ("b", 80)):
        f = b / name / part / "32768" / "cand" / "result.json"
        if not f.exists(): ok = False; continue
        r = json.load(open(f)); cmd = " ".join(map(str, r.get("cmd", [])))
        ok = ok and len(r["items"]) == n and all(len(i["slots"]) == 3 for i in r["items"])
        ok = ok and f"kv={kv}" in " ".join(map(str, r.get("banner", []))) and "--indexer-fp8" not in cmd
        pk = "R0-rebuild" if name.startswith("R0") else "R0-dense-q8"
        ok = ok and pk in cmd
print("pass" if ok else "fail")
PY
mkdir -p $GPUQ_JOB_DIR/cells; cd $B && tar cf - --exclude='*.bin' . | tar xf - -C $GPUQ_JOB_DIR/cells
exit 0
