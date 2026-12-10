. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# AS-04 greedy equivalence against the deployed control c072w (spec_probe2.py), AS-04 gates on, FP32 indexer, spec0 and
# dflash8.  Pass only if, in each mode and for every kind (text, code, reasoning, json, tool), the response hash
# (probe.json modes.<m>.equivalence.<kind>.sha) of the AS-04 engine equals the control's, with no error entry.
export BASALT_QWEN4_PROMPT_WHOLE=1
E=/nix/store/50qhqz1zc56zm04l7mw50lmsi9qjsb8l-basalt-qwen4-as04-0.7.2
C=/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2
[ "$(sha256sum $E/bin/basalt | cut -d" " -f1)" = 6b00b2a8b4581d3a20bc05c8080e78b03ff2dd065d4c741562a39ec57a479cf2 ] || { echo hash >&2; exit 2; }
[ "$(sha256sum $C/bin/basalt | cut -d" " -f1)" = 9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5 ] || { echo hash >&2; exit 2; }
PACK=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
B=/var/lib/foxfire/aftershock/eq4; rm -rf $B; mkdir -p $B
PR="$SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --serve-py $SERVE_PY --pack $PACK --prof $PROF --modes spec0,dflash8 --kinds text,code,reasoning,json,tool --conc 1,6 --nreq 8"
$PR --engine $C --out $B/c072w || true
(export BASALT_QWEN4_AS04_TAPROWS=1088 BASALT_QWEN4_AS04_GRAPH_MIB=0 BASALT_QWEN4_AS04_MEMLOG=1; $PR --engine $E --out $B/as04 || true)
$SERVE_PY/bin/python3 - <<'PY' > $GPUQ_JOB_DIR/verdict
import json
B = "/var/lib/foxfire/aftershock/eq4"
ok = True; rep = {}
try:
    c = json.load(open(f"{B}/c072w/probe.json"))["modes"]; a = json.load(open(f"{B}/as04/probe.json"))["modes"]
    for m in ("spec0", "dflash8"):
        for k in ("text", "code", "reasoning", "json", "tool"):
            x = c[m]["equivalence"].get(k, {}); y = a[m]["equivalence"].get(k, {})
            same = bool(x.get("sha")) and x.get("sha") == y.get("sha")
            rep[f"{m}/{k}"] = {"control": x.get("sha"), "as04": y.get("sha"), "same": same}
            ok = ok and same
    rep["dflash8_equals_spec0_in_as04"] = {k: a["dflash8"]["equivalence"].get(k, {}).get("sha") == a["spec0"]["equivalence"].get(k, {}).get("sha") for k in ("text", "code", "reasoning", "json", "tool")}
    rep["dflash8_equals_spec0_in_control"] = {k: c["dflash8"]["equivalence"].get(k, {}).get("sha") == c["spec0"]["equivalence"].get(k, {}).get("sha") for k in ("text", "code", "reasoning", "json", "tool")}
except Exception as ex:
    ok = False; rep["error"] = repr(ex)
json.dump(rep, open(f"{B}/equivalence_summary.json", "w"), indent=1)
print("pass" if ok else "fail")
PY
exit 0
