. /var/lib/foxfire/nw01/scripts/env_nw01.sh
chk() { [ "$(sha256sum $1/bin/basalt | cut -d" " -f1)" = $2 ] || { echo "hash $1" >&2; exit 2; }; }
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
# LV-05 final: basalt-lv05-up (arm F + upstream #2148/#2149 serve layer; no sampled-batch fix was needed) against the AS-06 arm F control:
# spec_probe2 greedy hashes (spec0, dflash8, 5 kinds, conc 1 and 6) and state_probe (isolation, reuse, cancel, retrieval) under DFlash2 depth 8, both engines in this job.
# Verdict: pass when every (mode, kind) response hash is present, non-error and equal between the engines, each probe's recorded command runs the engine under test,
# and each state check's ok flag and its sha fields equal the control's (the `reuse` check fails on the control too, as in AS-06 A/Fbal/Fmax: equal is the criterion).
export BASALT_QWEN4_PROMPT_WHOLE=1
export BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
E_F=/nix/store/7yi0zzqvnbqyqcbnhn8z6hsjzn885gpq-basalt-qwen4-as06-f-0.7.2
E_N=/nix/store/76wwzp89gfjx9j5gdyqwdsh2qnmv33rs-basalt-qwen4-lv05-up-0.7.2
chk $E_F dcf154e893d83193d1327252237d97392bad4ccd2055e0b9dd3a441086f3c619
chk $E_N 0130c123b5270ef3aa5855a628ac54dc71974045339c193f2dda94115b5b17fb
B=/var/lib/foxfire/leviathan/lv05/final; rm -rf $B; mkdir -p $B
for arm in ctl:$E_F new:$E_N; do
  n=${arm%%:*}; e=${arm#*:}
  $SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --engine $e --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $B/eq-$n \
    --modes spec0,dflash8 --kinds text,code,reasoning,json,tool --conc 1,6 --nreq 8 || true
  $SERVE_PY/bin/python3 /var/lib/foxfire/aftershock/state_probe.py --engine $e --serve-py $SERVE_PY --pack $KVP --out $B/state-$n --spec 8 --drafter dflash2 || true
done
ok=$($SERVE_PY/bin/python3 - "$B" "$E_F" "$E_N" <<'PY'
import json, sys
b, ef, en = sys.argv[1:4]
bad = []
try:
    p = {n: json.load(open(f"{b}/eq-{n}/probe.json")) for n in ("ctl", "new")}
    s = {n: json.load(open(f"{b}/state-{n}/state.json")) for n in ("ctl", "new")}
except Exception as ex:
    print("fail"); print("grader:", ex, file=sys.stderr); sys.exit(0)
for n, eng in (("ctl", ef), ("new", en)):
    if p[n]["engine"] != eng: bad.append(f"{n} engine")
    for mode in ("spec0", "dflash8"):
        m = p[n]["modes"].get(mode)
        if not m or not m["loaded"]: bad.append(f"{n} {mode} not loaded"); continue
        if not any(eng in c for c in m["cmd"]): bad.append(f"{n} {mode} cmd does not run {eng}")
for mode in ("spec0", "dflash8"):
    for kind in ("text", "code", "reasoning", "json", "tool"):
        try:
            a = p["ctl"]["modes"][mode]["equivalence"][kind]; c = p["new"]["modes"][mode]["equivalence"][kind]
        except Exception: bad.append(f"{mode} {kind} missing"); continue
        if "error" in a or "error" in c or not a.get("sha") or not c.get("sha"): bad.append(f"{mode} {kind} error")
        elif a["sha"] != c["sha"]: bad.append(f"{mode} {kind} differs")
cc, nc = s["ctl"].get("checks") or {}, s["new"].get("checks") or {}
if set(cc) != {"isolation", "retrieval", "reuse", "cancel"} or set(nc) != set(cc): bad.append("state checks incomplete")
for k in cc:
    if cc[k].get("ok") != nc.get(k, {}).get("ok"): bad.append(f"state {k} ok differs")
for k, f in (("reuse", "warm_sha"), ("reuse", "cold_sha"), ("cancel", "after_equals_cold"), ("isolation", "equal")):
    if cc.get(k, {}).get(f) != nc.get(k, {}).get(f): bad.append(f"state {k}.{f} differs")
for x in bad: print("grader:", x, file=sys.stderr)
print("fail" if bad else "pass")
PY
)
echo ${ok:-fail} > $GPUQ_JOB_DIR/verdict
exit 0
