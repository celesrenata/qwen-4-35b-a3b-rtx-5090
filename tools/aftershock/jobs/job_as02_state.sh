# AS-02 stage 1 state_probe (isolation, reuse with parking, cancel, retrieval) on the as02 engine with BASALT_QWEN4_LAUNCH_AHEAD=1, spec 0.
# Verdict = state_probe exit status (measured checks) and the ON log showing the gated window captured.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1
CW=/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2
CW_SHA=9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5
A2=/nix/store/zqpa7k8vlccplln66l1jwbxzzvhbd3pk-basalt-qwen4-as02-0.7.2
A2_SHA=145c0001421eed74209f050678b25bd9cef7a7bf83499309f8c628be39cf8d6a
for p in "$CW $CW_SHA" "$A2 $A2_SHA"; do set -- $p; [ "$(sha256sum $1/bin/basalt | cut -d" " -f1)" = "$2" ] || { echo hash $1 >&2; exit 2; }; done
J=$GPUQ_JOB_DIR; bad=0
echo "c072w $CW $CW_SHA; as02 $A2 $A2_SHA" | tee $J/binary.txt
D=/var/lib/foxfire/aftershock/as02/state; rm -rf $D
PR="$SERVE_PY/bin/python3 /var/lib/foxfire/aftershock/state_probe.py --serve-py $SERVE_PY --pack $KVP --spec 0"
$PR --engine $CW --out $D/control || echo "control state_probe rc=$?" >&2
BASALT_QWEN4_LAUNCH_AHEAD=1 $PR --engine $A2 --out $D/on || echo "ON state_probe rc=$?" >&2
cp $D/on/state.json $J/state_on.json; cp $D/control/state.json $J/state_control.json
# verdict: every check the c072w control passes, ON passes too; every check ON fails, the control fails the same way (same cached tokens);
# ON answers equal control answers where the probe records them; the engine reported launch-ahead windows released and run
$SERVE_PY/bin/python3 - <<PY > $J/verdict.why 2>&1 && echo pass > $J/verdict || echo fail > $J/verdict
import json, re, pathlib, sys
D = "$D"; ok = True
def need(c, m):
    global ok; print(("ok   " if c else "FAIL ") + m); ok = ok and bool(c)
on = json.load(open(D + "/on/state.json"))["checks"]; ct = json.load(open(D + "/control/state.json"))["checks"]
for k in ct:
    need(k in on, f"{k}: ON has the check")
    if ct[k]["ok"]: need(on[k]["ok"], f"{k}: control passes, ON passes")
    else: need(on[k].get("cached_tokens") == ct[k].get("cached_tokens"), f"{k}: control fails (pre-existing); ON cached_tokens {on[k].get('cached_tokens')} == control {ct[k].get('cached_tokens')}; ON ok={on[k]['ok']}")
need(all(on[k]["ok"] for k in ("isolation", "retrieval", "cancel")), "isolation, retrieval, cancel all pass on ON")
# the conversation-cache restore (the best test of in-place T==1 state after termination): ON's warm answer and cold answer must equal the control's, whatever each engine's own warm-vs-cold result
need(on["reuse"].get("warm_sha") and on["reuse"]["warm_sha"] == ct["reuse"].get("warm_sha"), f"reuse: ON warm answer sha {str(on['reuse'].get('warm_sha'))[:12]} == control warm answer sha {str(ct['reuse'].get('warm_sha'))[:12]}")
need(on["reuse"].get("cold_sha") and on["reuse"]["cold_sha"] == ct["reuse"].get("cold_sha"), "reuse: ON cold answer equals the control's cold answer")
t = "".join(p.read_text(errors="replace") for p in pathlib.Path(D + "/on").rglob("*") if p.is_file() and p.suffix in (".log", ".out"))
m = [int(x) for x in re.findall(r"(\\d+) released and run", t)]
need(m and max(m) > 0, f"ON engine reports {max(m) if m else None} launch-ahead windows released and run")
sys.exit(0 if ok else 1)
PY
cat $J/verdict.why
exit 0
