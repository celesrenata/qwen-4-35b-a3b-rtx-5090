# CROWN upstream expansion II FEAT-001 validation (gpuq job on esnixi): crown-up2 (crown-up + #2284 DFlash2 proposal ownership) against crown-up.
# Reads $HERE/crown_up2.env (CROWN_UP, CROWN_UP_SHA256, CROWN_ENGINE (crown-up2), CROWN_ENGINE_SHA256, CROWN_TESTS) and the files in $HERE: spec_probe_crown.py, lv01_smoke.py.
# Parts (each writes $O/<part>.verdict; the job verdict is pass only when every part is pass; no part may be skipped):
#   hash   engine and tests binaries sha256 gate
#   eq     spec_probe_crown.py greedy equivalence crown-up (ctl) vs crown-up2 (new): modes spec0,dflash8, kinds text,code,reasoning,json,tool, conc 1,6
#          (dflash8 conc 6 drives the batch draft path whose proposal banks #2284 rebinds); the engines' own session line and the
#          speculative windows / acceptance (acc= lines) are graded
#   basin  lv01_smoke.py resident vs streamed on crown-up2
HERE=/var/lib/foxfire/crown/up2/jobs
. $HERE/crown_up2.env
STEPS=${CROWN_STEPS:-hash,eq,basin}   # a skipped part makes the verdict "partial" (never "pass")
LINES=${CROWN_LINES:-1800}
E_F=/nix/store/7yi0zzqvnbqyqcbnhn8z6hsjzn885gpq-basalt-qwen4-as06-f-0.7.2
E_F_SHA=dcf154e893d83193d1327252237d97392bad4ccd2055e0b9dd3a441086f3c619
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
O=/var/lib/foxfire/crown/up2/run-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
has() { [[ ,$STEPS, == *,$1,* ]]; }
skip() { echo skipped > $O/$1.verdict; echo "$1 skipped (STEPS=$STEPS)"; }
# ---- hash gate
got=$(sha256sum $CROWN_ENGINE/bin/basalt | cut -d" " -f1)
gotu=$(sha256sum $CROWN_UP/bin/basalt | cut -d" " -f1)
gotf=$(sha256sum $E_F/bin/basalt | cut -d" " -f1)
if [ "$got" != "$CROWN_ENGINE_SHA256" ] || [ "$gotu" != "$CROWN_UP_SHA256" ] || [ "$gotf" != "$E_F_SHA" ]; then echo "engine hash mismatch: crown-up2 $got crown-up $gotu arm F $gotf" | tee $O/hash.txt; exit 2; fi
echo "crown-up2 $CROWN_ENGINE sha256 $got; crown-up $CROWN_UP sha256 $gotu; arm F sha256 $gotf" | tee $O/hash.txt
for t in mid_chain_parity dec_moe_parity kv_stream_parity; do
  [ -x $CROWN_TESTS/bin/$t ] || { echo "missing $CROWN_TESTS/bin/$t" | tee -a $O/hash.txt; exit 2; }
  echo "$t sha256 $(sha256sum $CROWN_TESTS/bin/$t | cut -d' ' -f1)" | tee -a $O/hash.txt
done
echo pass > $O/hash.verdict
# ---- greedy equivalence crown-up vs crown-up2
if has eq; then
B=$O/eq; mkdir -p $B
for arm in ctl:$CROWN_UP new:$CROWN_ENGINE; do
  n=${arm%%:*}; e=${arm#*:}
  $SERVE_PY/bin/python3 $HERE/spec_probe_crown.py --engine $e --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $B/$n \
    --modes spec0,dflash8 --kinds text,code,reasoning,json,tool --conc 1,6 --nreq 4 || true
done
$SERVE_PY/bin/python3 - "$B" "$CROWN_UP" "$CROWN_ENGINE" <<'PY' > $O/eq.verdict
import json, sys
b, eu, en = sys.argv[1:4]
try:
    p = {n: json.load(open(f"{b}/{n}/probe.json")) for n in ("ctl", "new")}
except Exception as ex:
    print("fail"); print("grader:", ex, file=sys.stderr); sys.exit(0)
bad = []
# identity from the engines' own output: the probe's cmd runs the engine path, each server's engine log says
# "session is up (engine 0.7.2)", dflash8 requests carried acc= lines (windows > 0, acceptance present)
for n, eng in (("ctl", eu), ("new", en)):
    if p[n]["engine"] != eng: bad.append(f"{n} engine")
    for mode in ("spec0", "dflash8"):
        m = p[n]["modes"].get(mode)
        if not m or not m["loaded"]: bad.append(f"{n} {mode} not loaded"); continue
        if not any(eng in c for c in m["cmd"]): bad.append(f"{n} {mode} cmd does not run {eng}")
        el = m.get("engine_lines") or []
        if not any("session is up (engine 0.7.2)" in l for l in el): bad.append(f"{n} {mode} engine log lacks its session line")
    m = p[n]["modes"].get("dflash8") or {}
    if not (m.get("windows") or 0) > 0 or not (m.get("acc_pct") or 0) > 0: bad.append(f"{n} dflash8 shows no speculative windows or acceptance (acc= lines)")
for mode in ("spec0", "dflash8"):
    for kind in ("text", "code", "reasoning", "json", "tool"):
        try:
            a = p["ctl"]["modes"][mode]["equivalence"][kind]; c = p["new"]["modes"][mode]["equivalence"][kind]
        except Exception: bad.append(f"{mode} {kind} missing"); continue
        if "error" in a or "error" in c or not a.get("sha") or not c.get("sha"): bad.append(f"{mode} {kind} error")
        elif a["sha"] != c["sha"]: bad.append(f"{mode} {kind} differs")
for x in bad: print("grader:", x, file=sys.stderr)
print("fail" if bad else "pass")
PY
echo "eq verdict: $(cat $O/eq.verdict)"
else skip eq; fi
# ---- BASIN smoke, once: resident vs streamed on crown-up2
if has basin; then
$SERVE_PY/bin/python3 $HERE/lv01_smoke.py --engine $CROWN_ENGINE --armf-engine $E_F --armf-sha256 $E_F_SHA --serve-py $SERVE_PY --pack $KVP --lines $LINES --out $O/basin > $O/basin.out 2>&1
tail -30 $O/basin.out
tail -1 $O/basin.out | sed -n 's/^VERDICT //p' > $O/basin.verdict; [ -s $O/basin.verdict ] || echo fail > $O/basin.verdict
echo "basin verdict: $(cat $O/basin.verdict)"
else skip basin; fi
R=pass; sum=""
for part in hash eq basin; do
  v=$(cat $O/$part.verdict 2>/dev/null || echo fail); sum="$sum $part=$v"
  if [ "$v" = fail ]; then R=fail; elif [ "$v" != pass ] && [ "$R" = pass ]; then R=partial; fi
done
echo $R > $GPUQ_JOB_DIR/verdict
echo "job verdict: $R ($sum )"
exit 0
