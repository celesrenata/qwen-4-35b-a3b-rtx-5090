# AS-02 stage 1 graph-level gaps (nsys --cuda-graph-trace=graph + graph_gaps.py) on c072w, as02 OFF, as02 OFF + --exp ple_dev=1 (pd), as02 ON, 2 repeats interleaved.
# Verdict: every capture produced graph gaps over >= 200 decode gaps and tokens; the ON capture has graphs; the gap medians are reported (the adopt decision is in the doc).
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1
CW=/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2
CW_SHA=9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5
A2=/nix/store/zqpa7k8vlccplln66l1jwbxzzvhbd3pk-basalt-qwen4-as02-0.7.2
A2_SHA=145c0001421eed74209f050678b25bd9cef7a7bf83499309f8c628be39cf8d6a
for p in "$CW $CW_SHA" "$A2 $A2_SHA"; do set -- $p; [ "$(sha256sum $1/bin/basalt | cut -d" " -f1)" = "$2" ] || { echo hash $1 >&2; exit 2; }; done
J=$GPUQ_JOB_DIR; bad=0
echo "c072w $CW $CW_SHA; as02 $A2 $A2_SHA" | tee $J/binary.txt
NSYS=/nix/store/sas94gbhj8nwgl3a6k8f8fgibaqm1jiq-cuda13.4-nsight_systems-2026.3.2.476/bin/nsys
D=/var/lib/foxfire/aftershock/as02/nsys; rm -rf $D; mkdir -p $D
arm() {  # arm TAG ENGINE ENVVAL [EXTRA]
  if [ -n "$3" ]; then export BASALT_QWEN4_LAUNCH_AHEAD=$3; else unset BASALT_QWEN4_LAUNCH_AHEAD; fi
  $SERVE_PY/bin/python3 /var/lib/foxfire/ascend/nsys_decode.py --engine $2 --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $D/$1 --tag KV --graph-trace graph --nsys $NSYS --reqs 4 --max-tokens 256 --extra="$4" || bad=1
  T=$($SERVE_PY/bin/python3 -c "import json;print(json.load(open('$D/$1/KV/summary.json'))['tokens_in_capture'])")
  $SERVE_PY/bin/python3 /var/lib/foxfire/overclock/graph_gaps.py $D/$1/KV/decode.sqlite $T --out $D/$1/gaps.json > $D/$1/gaps.log 2>&1 || bad=1
}
for r in 1 2; do arm cw_r$r $CW ""; arm off_r$r $A2 ""; arm pd_r$r $A2 "" "--exp ple_dev=1"; arm on_r$r $A2 1; done
unset BASALT_QWEN4_LAUNCH_AHEAD
$SERVE_PY/bin/python3 - <<PY > $J/verdict.why 2>&1 && echo pass > $J/verdict || echo fail > $J/verdict
import json, sys
D = "$D"; ok = True; tab = {}
def need(c, m):
    global ok; print(("ok   " if c else "FAIL ") + m); ok = ok and bool(c)
for arm in ("cw", "off", "pd", "on"):
    tab[arm] = []
    for r in (1, 2):
        try: g = json.load(open(f"{D}/{arm}_r{r}/gaps.json"))
        except Exception as e: need(False, f"{arm} r{r} gaps.json: {e}"); continue
        need(g["decode_gaps"] >= 200 and g["graphs"] > 0, f"{arm} r{r}: {g['decode_gaps']} decode gaps, {g['graphs']} graphs, {g['graphs_per_token']} graphs/token")
        tab[arm].append({"gap_p50_us": g["gap_us"]["p50"], "gap_sum_per_token_us": g["gap_us"]["sum_per_token"], "launch_p50_us": g["launch_us"]["p50"], "host_after_done_p50_us": g["host_after_done_us"]["p50"],
                         "graph_p50_us": g["graph_duration_us"]["p50"], "graphs_per_token": g["graphs_per_token"], "overlapping_pairs": g["overlapping_pairs"]})
import pathlib, re
for r in (1, 2):   # the as02 OFF engine (variable unset) must not touch launch-ahead, and its graph and gap counts must equal c072w's
    g0 = json.load(open(f"{D}/cw_r{r}/gaps.json"))
    for arm in ("off", "pd"):
        g = json.load(open(f"{D}/{arm}_r{r}/gaps.json"))
        need(g["decode_gaps"] == g0["decode_gaps"] and g["graphs"] == g0["graphs"], f"{arm} r{r}: {g['graphs']} graphs / {g['decode_gaps']} gaps == c072w {g0['graphs']} / {g0['decode_gaps']}")
        t = "".join(p.read_text(errors="replace") for p in pathlib.Path(f"{D}/{arm}_r{r}").rglob("*") if p.is_file() and p.suffix in (".log", ".out"))
        need("launch-ahead" not in t, f"{arm} r{r}: engine log has no launch-ahead line")
for r in (1, 2):
    t = "".join(p.read_text(errors="replace") for p in pathlib.Path(f"{D}/on_r{r}").rglob("*") if p.is_file() and p.suffix in (".log", ".out"))
    m = [int(x) for x in re.findall(r"(\\d+) released and run", t)]
    need(m and max(m) > 0, f"ON r{r}: engine reports {max(m) if m else None} launch-ahead windows released and run")
json.dump(tab, open("$J/gaps.json", "w"), indent=1); print(json.dumps(tab, indent=1))
sys.exit(0 if ok else 1)
PY
ARMS=""; for r in 1 2; do for a in cw off pd on; do ARMS="$ARMS ${a}_r$r"; done; done
$SERVE_PY/bin/python3 /var/lib/foxfire/aftershock/as02_graph_span.py $ARMS > $J/span_per_token.json 2>$J/span.err
cat $J/verdict.why
exit 0
