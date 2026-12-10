. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# AS-04 greedy equivalence, third engine (adds LANE1_VMM).  spec_probe2.py on the control c072w, then on the AS-04 engine with its gates
# off and with LANE1_WS, LANE1_VMM, SPEC_ROWS and GRAPH_MIB=0 on; FP32 indexer; modes spec0, dflash8, dflash4.
# Pass only if (1) every mode/kind response hash of the gates-on run equals the control's and (2) the gates-on and
# gates-off runs of the AS-04 engine log the same 'drafts accepted A of B' for each fixed equivalence request (the same
# drafts, so the drafter's prompt commits computed the same K/V).  Fields read from probe.json and engine.log.
export BASALT_QWEN4_PROMPT_WHOLE=1
E=/nix/store/a28a987wqbh3s6m609a4cnnxlkcwak1d-basalt-qwen4-as04-0.7.2
C=/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2
[ "$(sha256sum $E/bin/basalt | cut -d" " -f1)" = 102da19f1467cd9dd3ad4cdb87a8a9c47a08c99b20145c6700e96b33d0e963eb ] || { echo hash >&2; exit 2; }
[ "$(sha256sum $C/bin/basalt | cut -d" " -f1)" = 9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5 ] || { echo hash >&2; exit 2; }
PACK=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
B=/var/lib/foxfire/aftershock/eq6; rm -rf $B; mkdir -p $B
PR="$SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --serve-py $SERVE_PY --pack $PACK --prof $PROF --modes spec0,dflash8,dflash4 --kinds text,code,reasoning,json,tool --conc 1,6 --nreq 8"
$PR --engine $C --out $B/c072w || true
$PR --engine $E --out $B/as04-off || true
(export BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0 BASALT_QWEN4_AS04_MEMLOG=1; $PR --engine $E --out $B/as04-on || true)
$SERVE_PY/bin/python3 - <<'PY' > $GPUQ_JOB_DIR/verdict
import json, glob, re
B = "/var/lib/foxfire/aftershock/eq6"; K = ("text", "code", "reasoning", "json", "tool"); M = ("spec0", "dflash8", "dflash4")
ok = True; rep = {"hash": {}, "drafts": {}}
def accepted(run, mode):
    logs = sorted(glob.glob(f"{B}/{run}/{mode}/home/.cache/basalt/*/engine.log"))
    lines = re.findall(r"drafts accepted (\d+) of (\d+)", open(logs[-1]).read()) if logs else []
    # request order: a warm-up, then per kind its fixed request and 2 x 8 throughput requests (conc 1 and 6)
    return [lines[1 + i * 17] if len(lines) > 1 + i * 17 else None for i in range(len(K))]
try:
    c = json.load(open(f"{B}/c072w/probe.json"))["modes"]; a = json.load(open(f"{B}/as04-on/probe.json"))["modes"]
    for m in M:
        for k in K:
            x = c[m]["equivalence"].get(k, {}).get("sha"); y = a[m]["equivalence"].get(k, {}).get("sha")
            rep["hash"][f"{m}/{k}"] = {"control": x, "as04_on": y, "same": bool(x) and x == y}
            ok = ok and bool(x) and x == y
    for m in ("dflash8", "dflash4"):
        off, on = accepted("as04-off", m), accepted("as04-on", m)
        rep["drafts"][m] = {"off": off, "on": on, "same": off == on and None not in off}
        ok = ok and off == on and None not in off
except Exception as ex:
    ok = False; rep["error"] = repr(ex)
json.dump(rep, open(f"{B}/equivalence_summary.json", "w"), indent=1)
print("pass" if ok else "fail")
PY
exit 0
