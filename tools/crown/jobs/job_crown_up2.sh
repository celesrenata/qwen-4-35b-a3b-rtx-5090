# CROWN upstream expansion II validation (gpuq job on esnixi): crown-up2 (crown-up + #2284 ownership, FEAT-002: #2385 #2387 #2323 #2331 #2380) against crown-up.
# Reads $HERE/crown_up2.env (CROWN_UP, CROWN_UP_SHA256, CROWN_ENGINE (crown-up2), CROWN_ENGINE_SHA256, CROWN_TESTS) and the files in $HERE: spec_probe_crown.py, lv01_smoke.py.
# Parts (each writes $O/<part>.verdict; the job verdict is pass only when every part is pass; no part may be skipped):
#   hash   engine and tests binaries sha256 gate
#   par    hc_fp8_mix_parity, hc_fused_parity, mmvf_multi_parity (#2385, #2387): exit status plus the programs' own final lines
#   eq     spec_probe_crown.py greedy equivalence crown-up (ctl) vs crown-up2 (new): modes spec0,dflash8, kinds text,code,reasoning,json,tool, conc 1,6
#          (dflash8 conc 6 drives the batch draft path whose proposal banks #2284 rebinds); the engines' own session line and the
#          speculative windows / acceptance (acc= lines) are graded
#   basin  lv01_smoke.py resident vs streamed on crown-up2
#   depth  #2323 BASALT_QWEN4_COST_DEPTH=1 two solo DFlash2 requests; grader needs the engine's "cost-aware draft depth active for solo DFlash2" line
#   yield  #2331 BASALT_QWEN4_PREFILL_YIELD=1 two ~88k-token prompts and a short request, against the same run with the switch off; grader needs the engine's
#          "alone: the prompt read goes in parts; part 0..65536" line (prefill_yieldable() is false for qwen4exp, so no give-way line is expected);
#          both arms run without BASALT_QWEN4_PROMPT_WHOLE, which makes prefill_window_rows() 0 and so turns #2331's alone grid off; output equality on/off is reported as info
#   reply  #2380 BASALT_QWEN4_REPLY_REUSE=1 a turn continued under another session onto an empty slot while a third request decodes (mtp drafter, int8 KV); grader needs the engine's "gave back N tokens ... (all it holds)" line
HERE=/var/lib/foxfire/crown/up2/jobs
. $HERE/crown_up2.env
STEPS=${CROWN_STEPS:-hash,par,eq,basin,depth,yield,reply}   # a skipped part makes the verdict "partial" (never "pass")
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
for t in mid_chain_parity dec_moe_parity kv_stream_parity hc_fp8_mix_parity hc_fused_parity mmvf_multi_parity; do
  [ -x $CROWN_TESTS/bin/$t ] || { echo "missing $CROWN_TESTS/bin/$t" | tee -a $O/hash.txt; exit 2; }
  echo "$t sha256 $(sha256sum $CROWN_TESTS/bin/$t | cut -d' ' -f1)" | tee -a $O/hash.txt
done
echo pass > $O/hash.verdict
# ---- #2385/#2387 parity programs (GPU): exit status and the programs' own final lines
if has par; then
P=$O/par; mkdir -p $P; bad=0
$CROWN_TESTS/bin/hc_fp8_mix_parity > $P/hc_fp8_mix.out 2>&1; rc1=$?
$CROWN_TESTS/bin/mmvf_multi_parity 20 > $P/mmvf_multi.out 2>&1; rc2=$?
$CROWN_TESTS/bin/hc_fused_parity 20 1 8 --check-only --stress 200 > $P/hc_fused.out 2>&1; rc3=$?
tail -4 $P/hc_fp8_mix.out; tail -2 $P/mmvf_multi.out; tail -3 $P/hc_fused.out
echo "exit status: hc_fp8_mix_parity $rc1, mmvf_multi_parity $rc2, hc_fused_parity $rc3"
[ $rc1 -eq 0 ] && [ $rc2 -eq 0 ] && [ $rc3 -eq 0 ] || bad=1
grep -q "^hc_fp8_mix_parity: 0 window/token mismatches (must be 0)" $P/hc_fp8_mix.out || { echo "grader: hc_fp8_mix_parity lacks its zero-mismatch line"; bad=1; }
grep -q "wide T=81..256 vs T=1: 0 mismatches (must be 0)" $P/hc_fp8_mix.out || { echo "grader: hc_fp8_mix_parity lacks its wide-window line"; bad=1; }
[ "$(tail -1 $P/mmvf_multi.out)" = PASSED ] || { echo "grader: mmvf_multi_parity last line is not PASSED"; bad=1; }
grep -qE "^hc_fused_parity: [1-9][0-9]* stuck reads" $P/hc_fused.out && { echo "grader: hc_fused_parity stuck reads"; bad=1; }
if [ $bad = 0 ]; then echo pass > $O/par.verdict; else echo fail > $O/par.verdict; fi
echo "par verdict: $(cat $O/par.verdict)"
else skip par; fi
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
sys.path.insert(0, "/var/lib/foxfire/crown/up2/jobs"); import identity_guard as guard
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
        wa, wc = guard.why(a), guard.why(c)   # identity_guard.py is staged beside the job: equal hashes of two failed or truncated requests are not identity
        if wa or wc or not a.get("sha") or not c.get("sha"): bad.append(f"{mode} {kind} incomplete: ctl {wa}, new {wc}")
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
# ---- one short probe per switchable item, its switch on (probe_up2.py); the grader reads the engine's own lines from probe.json
grade_probe() {   # name, scenario, regexes the engine_lines must each match (any line), minimum requests
  local name=$1 scen=$2; shift 2
  $SERVE_PY/bin/python3 - "$O/$name/probe.json" "$CROWN_ENGINE" "$@" <<'PY' > $O/$name.verdict
import json, re, sys
path, eng, pats = sys.argv[1], sys.argv[2], sys.argv[3:]
try: p = json.load(open(path))
except Exception as ex: print("fail"); print("grader:", ex, file=sys.stderr); sys.exit(0)
bad = []
if not p.get("loaded"): bad.append("not loaded")
if p.get("error"): bad.append("error " + str(p["error"]))
if p.get("engine") != eng or not any(eng in c for c in p.get("cmd", [])): bad.append("probe did not run " + eng)
L = p.get("engine_lines") or []
if not any("session is up (engine 0.7.2)" in l for l in L): bad.append("engine log lacks its session line")
for pat in pats:
    if not any(re.search(pat, l) for l in L): bad.append("engine lines lack /" + pat + "/")
rq = p.get("requests") or []
if len(rq) < 2 or any(not (r.get("completion_tokens") or 0) > 0 or not r.get("sha") for r in rq): bad.append("a request returned no tokens")
for x in bad: print("grader:", x, file=sys.stderr)
print("fail" if bad else "pass")
PY
  echo "$name verdict: $(cat $O/$name.verdict)"
}
if has depth; then
BASALT_QWEN4_COST_DEPTH=1 $SERVE_PY/bin/python3 $HERE/probe_up2.py --engine $CROWN_ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $O/depth --scenario depth || true
grade_probe depth depth 'up2: BASALT_QWEN4_COST_DEPTH=1, cost-aware draft depth active for solo DFlash2'
else skip depth; fi
if has yield; then
env -u BASALT_QWEN4_PROMPT_WHOLE BASALT_QWEN4_PREFILL_YIELD=1 $SERVE_PY/bin/python3 $HERE/probe_up2.py --engine $CROWN_ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $O/yield --scenario yield || true
env -u BASALT_QWEN4_PROMPT_WHOLE $SERVE_PY/bin/python3 $HERE/probe_up2.py --engine $CROWN_ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $O/yield_off --scenario yield || true
grade_probe yield yield 'up2: BASALT_QWEN4_PREFILL_YIELD=1' 'alone: the prompt read goes in parts; part 0\.\.65536 of \d+ tokens'
# the same requests with the switch off: the off arm must show neither line; equal or different outputs are reported (info), not graded,
# because the requests overlap and the part split may change rounding (the PR's own caveat) - which is why the item is opt-in
$SERVE_PY/bin/python3 - $O/yield/probe.json $O/yield_off/probe.json > $O/yield.verdict.tmp <<'PY'
import json, sys
a, b = (json.load(open(x)) for x in sys.argv[1:3]); bad = []
ra = {r["name"]: r for r in a["requests"]}; rb = {r["name"]: r for r in b["requests"]}
for n in ("long1", "long2", "short"):
    if n not in ra or n not in rb: bad.append(n + " missing")
    else: print("info:", n, "output sha", "equal" if ra[n]["sha"] == rb[n]["sha"] else "DIFFERENT", "between switch on and off", file=sys.stderr)
if ra.get("long1", {}).get("prompt_tokens", 0) < 65536 + 16384: bad.append("long prompt too short to split")
if any(("goes in parts" in l) or ("up2:" in l) for l in b["engine_lines"]): bad.append("off arm shows an up2 or part line")
if not b.get("loaded") or b.get("env", {}).get("BASALT_QWEN4_PREFILL_YIELD"): bad.append("off arm not a clean default run")
for x in bad: print("grader:", x, file=sys.stderr)
print("fail" if bad else "pass")
PY
[ "$(cat $O/yield.verdict)" = pass ] && [ "$(cat $O/yield.verdict.tmp)" = pass ] || echo fail > $O/yield.verdict
echo "yield verdict (with the off arm): $(cat $O/yield.verdict)"
else skip yield; fi
if has reply; then
BASALT_QWEN4_REPLY_REUSE=1 $SERVE_PY/bin/python3 $HERE/probe_up2.py --engine $CROWN_ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $O/reply --scenario reply || true
grade_probe reply reply 'up2: BASALT_QWEN4_REPLY_REUSE=1' 'gave back \d+ tokens of this conversation \(all it holds\)'
else skip reply; fi
R=pass; sum=""
for part in hash par eq basin depth yield reply; do
  v=$(cat $O/$part.verdict 2>/dev/null || echo fail); sum="$sum $part=$v"
  if [ "$v" = fail ]; then R=fail; elif [ "$v" != pass ] && [ "$R" = pass ]; then R=partial; fi
done
echo $R > $GPUQ_JOB_DIR/verdict
echo "job verdict: $R ($sum )"
exit 0
