# AS-03 engine equivalence: spec_probe2 (greedy, fixed prompt per kind) for control c072w and the as03e engine (MID_I8_CAND default 3), modes spec0 and dflash8,
# kinds text,code,reasoning,json,tool, concurrency 1 and 6, 8 requests. Two repeats each, interleaved. Pass only if every kind's greedy output hash and
# completion token count equal c072w's in both modes and the control is reproducible across repeats; any missing field, load failure or error fails it.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1
CW=/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2
CW_SHA=9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5
EN=/nix/store/fg0jwpvbc6bccfgvd0zpmlla176s4sws-basalt-qwen4-as03-eng-0.7.2
EN_SHA=e2e03f19f2bcea38f5964f0b6eb6d347983122c64f07bb4918d1a0b408d6c73e
for p in "$CW $CW_SHA" "$EN $EN_SHA"; do set -- $p; [ "$(sha256sum $1/bin/basalt | cut -d" " -f1)" = "$2" ] || { echo hash $1 >&2; exit 2; }; done
J=$GPUQ_JOB_DIR; bad=0
echo "c072w $CW $CW_SHA; as03e $EN $EN_SHA" | tee $J/binary.txt
D=/var/lib/foxfire/aftershock/as03/eq; rm -rf $D; mkdir -p $D
for r in 1 2; do
  for arm in "cw $CW" "en $EN"; do set -- $arm
    $SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --engine $2 --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $D/$1_r$r --modes spec0,dflash8 --kinds text,code,reasoning,json,tool --conc 1,6 --nreq 8 || bad=1
  done
done
$SERVE_PY/bin/python3 - <<PY > $J/verdict.why 2>&1 && echo pass > $J/verdict || echo fail > $J/verdict
import json, sys
D = "$D"; ok = True
def need(c, m):
    global ok; print(("ok   " if c else "FAIL ") + m); ok = ok and bool(c)
def load(a, r):
    try: return json.load(open(f"{D}/{a}_r{r}/probe.json"))["modes"]
    except Exception as e: print("FAIL probe", a, r, e); return None
for r in (1, 2):
    c, e = load("cw", r), load("en", r)
    if c is None or e is None: ok = False; continue
    for mode in ("spec0", "dflash8"):
        need(c[mode]["loaded"] and e[mode]["loaded"], f"r{r} {mode} both engines loaded")
        need(len([x for x in e[mode]["cells"] if "aggregate_tok_s" in x]) == 10 and not any("error" in x for x in e[mode]["cells"]), f"r{r} {mode} as03e 10 cells measured, no errors")
        for k, v in c[mode]["equivalence"].items():
            w = e[mode]["equivalence"].get(k, {})
            need("sha" in v and "sha" in w and v["sha"] == w["sha"] and v["completion_tokens"] == w["completion_tokens"] and v["completion_tokens"] > 16,
                 f"r{r} {mode} {k}: as03e {w.get('sha','?')[:12]}/{w.get('completion_tokens')} tok == c072w {v.get('sha','?')[:12]}/{v.get('completion_tokens')} tok")
a, b = load("cw", 1), load("cw", 2)
if a and b:
    for mode in a:
        for k, v in a[mode]["equivalence"].items(): need(v.get("sha") == b[mode]["equivalence"][k].get("sha"), f"c072w {mode} {k} reproducible across repeats")
sys.exit(0 if ok else 1)
PY
cat $J/verdict.why
exit 0
