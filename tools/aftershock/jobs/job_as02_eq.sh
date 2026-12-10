# AS-02 stage 1 equivalence + unprofiled tok/s: spec_probe2 --modes spec0 --conc 1 on c072w, as02 OFF, as02 OFF with --exp ple_dev=1 (pd: the device PLE gather ON uses, without launch-ahead), as02 ON, 3 repeats each (interleaved).
# Verdict: every arm loaded; per kind, the fixed-prompt greedy sha of as02 OFF and as02 ON equals c072w (the doc reports any difference); ON launch-ahead active in its log.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1
CW=/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2
CW_SHA=9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5
A2=/nix/store/zqpa7k8vlccplln66l1jwbxzzvhbd3pk-basalt-qwen4-as02-0.7.2
A2_SHA=145c0001421eed74209f050678b25bd9cef7a7bf83499309f8c628be39cf8d6a
for p in "$CW $CW_SHA" "$A2 $A2_SHA"; do set -- $p; [ "$(sha256sum $1/bin/basalt | cut -d" " -f1)" = "$2" ] || { echo hash $1 >&2; exit 2; }; done
J=$GPUQ_JOB_DIR; bad=0
echo "c072w $CW $CW_SHA; as02 $A2 $A2_SHA" | tee $J/binary.txt
D=/var/lib/foxfire/aftershock/as02/eq; rm -rf $D; mkdir -p $D
RUN="$SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --serve-py $SERVE_PY --pack $KVP --prof $PROF --modes spec0 --kinds text,code,reasoning,json,tool --conc 1 --nreq 6 --max-tokens 384"
for r in 1 2 3; do
  $RUN --engine $CW --out $D/cw_r$r || bad=1
  $RUN --engine $A2 --out $D/off_r$r || bad=1
  $RUN --engine $A2 --out $D/pd_r$r --extra="--exp ple_dev=1" || bad=1
  BASALT_QWEN4_LAUNCH_AHEAD=1 $RUN --engine $A2 --out $D/on_r$r || bad=1
done
$SERVE_PY/bin/python3 - <<PY > $J/verdict.why 2>&1 && echo pass > $J/verdict || echo fail > $J/verdict
import json, statistics, glob, sys, re
D = "$D"; ok = True
def need(c, m):
    global ok; print(("ok   " if c else "FAIL ") + m); ok = ok and bool(c)
def load(a, r): return json.load(open(f"{D}/{a}_r{r}/probe.json"))["modes"]["spec0"]
tps = {}
for arm in ("cw", "off", "pd", "on"):
    tps[arm] = []
    for r in (1, 2, 3):
        m = load(arm, r); need(m["loaded"], f"{arm} r{r} loaded")
        cells = [c for c in m["cells"] if "aggregate_tok_s" in c]; need(len(cells) == 5, f"{arm} r{r} 5 kinds measured")
        tps[arm].append({c["kind"]: c["aggregate_tok_s"] for c in cells})
for r in (1, 2, 3):
    ref = load("cw", r)["equivalence"]
    for arm in ("off", "pd", "on"):
        eq = load(arm, r)["equivalence"]
        for k in ref: need("sha" in ref[k] and "sha" in eq.get(k, {}) and ref[k]["sha"] == eq[k]["sha"], f"{arm} r{r} {k} greedy output equals c072w")
for r in (1, 2, 3):   # greedy reproducibility of the control itself
    for k, v in load("cw", 1)["equivalence"].items(): need(v.get("sha") == load("cw", r)["equivalence"][k].get("sha"), f"c072w r{r} {k} reproducible")
out = {}
for arm in tps:
    out[arm] = {k: [t[k] for t in tps[arm]] for k in tps[arm][0]}
    out[arm]["median_of_kinds_mean"] = statistics.median([statistics.mean(t.values()) for t in tps[arm]])
for arm in tps:   # the engine's own decode rate per request (server "done" lines, tg=384: decode only, no prefill), median over the arm
    v = []
    for r in (1, 2, 3):
        v += [float(x) for x in re.findall(r"tg=384 ([0-9.]+)t/s", open(f"{D}/{arm}_r{r}/spec0/server.out").read())]
    need(len(v) >= 60, f"{arm}: {len(v)} server decode rates")
    out[arm]["server_tg_tok_s_median"] = statistics.median(v) if v else None
json.dump(out, open("$J/toks.json", "w"), indent=1); print(json.dumps(out))
# the ON arm must have run launch-ahead windows: the engine's own exit report line says how many were released and run
import pathlib
rel = []
for r in (1, 2, 3):
    t = "".join(p.read_text(errors="replace") for p in pathlib.Path(f"{D}/on_r{r}/spec0").rglob("*") if p.is_file() and p.suffix in (".log", ".out"))
    m = [int(x.group(1)) for x in re.finditer(r"(\\d+) released and run", t)]
    rel.append(max(m) if m else None); need(m and max(m) > 0, f"ON r{r}: engine reports {rel[-1]} launch-ahead windows released and run")
json.dump(rel, open("$J/released.json", "w"))
off = "".join(p.read_text(errors="replace") for r in (1, 2, 3) for p in pathlib.Path(f"{D}/off_r{r}/spec0").rglob("*") if p.is_file() and p.suffix in (".log", ".out"))
need("released and run" not in off or all(int(x) == 0 for x in re.findall(r"(\\d+) released and run", off)), "OFF arm ran no launch-ahead windows")
sys.exit(0 if ok else 1)
PY
cat $J/verdict.why
exit 0
