# AS-02 stage 3 (speculative, --spec 8 --drafter dflash2): does BASALT_QWEN4_LAUNCH_AHEAD change anything under DFlash2? spec_probe2 --modes dflash8, conc 1,6, c072w vs as02 OFF vs as02 ON, 2 repeats interleaved.
# Verdict: every arm loaded; per kind the fixed-prompt greedy sha of OFF and ON equals c072w; ON released no launch-ahead window (the engine's exit report, if present, must not show released > 0; the feature must not act on a T>1 window); tok/s medians reported.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1
CW=/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2
CW_SHA=9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5
A2=/nix/store/zqpa7k8vlccplln66l1jwbxzzvhbd3pk-basalt-qwen4-as02-0.7.2
A2_SHA=145c0001421eed74209f050678b25bd9cef7a7bf83499309f8c628be39cf8d6a
for p in "$CW $CW_SHA" "$A2 $A2_SHA"; do set -- $p; [ "$(sha256sum $1/bin/basalt | cut -d" " -f1)" = "$2" ] || { echo hash $1 >&2; exit 2; }; done
J=$GPUQ_JOB_DIR; bad=0
echo "c072w $CW $CW_SHA; as02 $A2 $A2_SHA" | tee $J/binary.txt
D=/var/lib/foxfire/aftershock/as02/eq3; rm -rf $D; mkdir -p $D
RUN="$SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --serve-py $SERVE_PY --pack $KVP --prof $PROF --modes dflash8 --kinds text,code,reasoning,json,tool --conc 1,6 --nreq 6 --max-tokens 384"
for r in 1 2; do
  $RUN --engine $CW --out $D/cw_r$r || bad=1
  $RUN --engine $A2 --out $D/off_r$r || bad=1
  BASALT_QWEN4_LAUNCH_AHEAD=1 $RUN --engine $A2 --out $D/on_r$r || bad=1
done
$SERVE_PY/bin/python3 - <<PY > $J/verdict.why 2>&1 && echo pass > $J/verdict || echo fail > $J/verdict
import json, statistics, re, pathlib, sys
D = "$D"; ok = True
def need(c, m):
    global ok; print(("ok   " if c else "FAIL ") + m); ok = ok and bool(c)
def load(a, r): return json.load(open(f"{D}/{a}_r{r}/probe.json"))["modes"]["dflash8"]
tps = {}
for arm in ("cw", "off", "on"):
    tps[arm] = {}
    for r in (1, 2):
        m = load(arm, r); need(m["loaded"], f"{arm} r{r} loaded")
        cells = [c for c in m["cells"] if "aggregate_tok_s" in c]; need(len(cells) == 10, f"{arm} r{r} 10 kind x conc cells measured")
        for c in cells: tps[arm].setdefault(f"{c['kind']}_c{c['conc']}", []).append(c["aggregate_tok_s"])
for r in (1, 2):
    ref = load("cw", r)["equivalence"]
    for arm in ("off", "on"):
        eq = load(arm, r)["equivalence"]
        for k in ref: need("sha" in ref[k] and "sha" in eq.get(k, {}) and ref[k]["sha"] == eq[k]["sha"], f"{arm} r{r} {k} greedy output equals c072w (dflash8)")
for k, v in load("cw", 1)["equivalence"].items(): need(v.get("sha") == load("cw", 2)["equivalence"][k].get("sha"), f"c072w {k} reproducible across repeats")
out = {arm: {k: statistics.median(v) for k, v in tps[arm].items()} for arm in tps}
for arm in out: out[arm]["median_of_cells"] = statistics.median(out[arm].values())
for arm in ("cw", "off", "on"):
    v = []
    for r in (1, 2): v += [int(x) for x in re.findall(r"acc=(\\d+)%", open(f"{D}/{arm}_r{r}/dflash8/server.out").read())]
    out[arm]["acc_pct_median"] = statistics.median(v) if v else None
    need(len(v) >= 60, f"{arm}: {len(v)} accept lines from the engine")
json.dump(out, open("$J/toks.json", "w"), indent=1); print(json.dumps(out))
def text(arm): return "".join(p.read_text(errors="replace") for r in (1, 2) for p in pathlib.Path(f"{D}/{arm}_r{r}/dflash8").rglob("*") if p.is_file() and p.suffix in (".log", ".out"))
on = text("on"); rel = [int(x) for x in re.findall(r"(\\d+) released and run", on)]
need(not rel or max(rel) == 0, f"ON under dflash2: launch-ahead released {max(rel) if rel else 'no (no report line)'} windows")
json.dump({"released": rel, "refusals": sorted(set(re.findall(r"launch-ahead: refused \\(([^)]*)\\)", on)))}, open("$J/la_lines.json", "w"))
sys.exit(0 if ok else 1)
PY
cat $J/verdict.why
exit 0
