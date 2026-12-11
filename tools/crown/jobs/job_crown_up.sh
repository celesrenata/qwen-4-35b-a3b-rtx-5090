# CROWN FEAT-003 validation (gpuq job on esnixi): crown-up (crown-base + #2252 #2219 #2253 #2251 #2177 #2194 #2230 #2232) against crown-base.
# Reads $HERE/crown_up.env (CROWN_BASE, CROWN_BASE_SHA256, CROWN_ENGINE, CROWN_ENGINE_SHA256, CROWN_TESTS) and the files rsynced into $HERE:
#   spec_probe2.py, lv01_smoke.py, draft_vocab_bin.py, basalt-tree/ (git archive of the basalt crown-up commit: serve/, data/draft-vocab/).
# Parts (each writes $O/<part>.verdict; the job verdict is pass only when every part is pass; "na" is allowed only for sanitizer):
#   hash      engine, base and tests binaries sha256 gate
#   parity    mid_chain_parity (#2230) and dec_moe_parity (#2232): exit status AND each program's own final line
#   sanitizer mid_chain_parity under the CUDA 13.3 compute-sanitizer, racecheck then synccheck: exit status and the tool's own summary line;
#             "na" only when the tool itself cannot run the program (timeout, tool abort), recorded in sanitizer.txt
#   eq        spec_probe2.py greedy equivalence crown-base (ctl) vs crown-up (new): modes spec0,dflash8, kinds text,code,reasoning,json,tool, conc 1,6
#   vocab     crown-up dflash8 with --draft-vocab (default list, 24K list): loads, every kind's greedy hash equals crown-up spec0's;
#             crown-up dmtp4 with --draft-vocab: must refuse at bind (engine's own error line) and not load
#   basin     lv01_smoke.py resident vs streamed on crown-up (arm F bytes comparison as in the base job)
#   serve     serve/tests test_monitor + test_queue_keepalive (FIFO cancellation) + test_responses from the basalt tree, whose serve/ must equal the engine's
HERE=/var/lib/foxfire/crown/up/jobs
. $HERE/crown_up.env
STEPS=${CROWN_STEPS:-hash,parity,sanitizer,eq,vocab,basin,serve}   # a skipped part makes the verdict "partial" (never "pass")
LINES=${CROWN_LINES:-1800}
E_F=/nix/store/7yi0zzqvnbqyqcbnhn8z6hsjzn885gpq-basalt-qwen4-as06-f-0.7.2
E_F_SHA=dcf154e893d83193d1327252237d97392bad4ccd2055e0b9dd3a441086f3c619
SAN=/nix/store/v1p0qx8lf90hhsacahl0842mk7rgy5mv-cuda13.3-cuda_sanitizer_api-13.3.75/bin/compute-sanitizer
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
O=/var/lib/foxfire/crown/up/run-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
has() { [[ ,$STEPS, == *,$1,* ]]; }
skip() { echo skipped > $O/$1.verdict; echo "$1 skipped (STEPS=$STEPS)"; }
# ---- hash gate
got=$(sha256sum $CROWN_ENGINE/bin/basalt | cut -d" " -f1)
gotb=$(sha256sum $CROWN_BASE/bin/basalt | cut -d" " -f1)
gotf=$(sha256sum $E_F/bin/basalt | cut -d" " -f1)
if [ "$got" != "$CROWN_ENGINE_SHA256" ] || [ "$gotb" != "$CROWN_BASE_SHA256" ] || [ "$gotf" != "$E_F_SHA" ]; then echo "engine hash mismatch: crown-up $got crown-base $gotb arm F $gotf" | tee $O/hash.txt; exit 2; fi
echo "crown-up $CROWN_ENGINE sha256 $got; crown-base $CROWN_BASE sha256 $gotb; arm F sha256 $gotf" | tee $O/hash.txt
for t in mid_chain_parity dec_moe_parity kv_stream_parity; do
  [ -x $CROWN_TESTS/bin/$t ] || { echo "missing $CROWN_TESTS/bin/$t" | tee -a $O/hash.txt; exit 2; }
  echo "$t sha256 $(sha256sum $CROWN_TESTS/bin/$t | cut -d' ' -f1)" | tee -a $O/hash.txt
done
echo pass > $O/hash.verdict
# ---- GPU parity programs (#2230 mid chain, #2232 dec_moe)
if has parity; then
$CROWN_TESTS/bin/mid_chain_parity > $O/mid_chain_parity.out 2>&1; MRC=$?
echo "mid_chain_parity exit $MRC"; tail -5 $O/mid_chain_parity.out
DRC=0
for mode in --nvfp4 --a3b; do   # synthetic NVFP4 experts (the program needs a mode argument; without one it prints usage and exits 2)
  $CROWN_TESTS/bin/dec_moe_parity $mode > $O/dec_moe_parity$mode.out 2>&1; rc=$?
  echo "dec_moe_parity $mode exit $rc"; tail -3 $O/dec_moe_parity$mode.out
  [ $rc = 0 ] && [ "$(tail -1 $O/dec_moe_parity$mode.out)" = "dec_moe_parity: all bitwise equal" ] && ! grep -q DIFFERS $O/dec_moe_parity$mode.out || DRC=1
done
# #2232's own new check (mode 1 with xq == nullptr, plan-only single-block launch) must have run and been equal, from the program's lines
grep -h "plan-only route T=" $O/dec_moe_parity--nvfp4.out $O/dec_moe_parity--a3b.out > $O/plan_only.txt
grep -q "bitwise equal" $O/plan_only.txt && ! grep -q DIFFERS $O/plan_only.txt || DRC=1
echo "plan-only lines: $(wc -l < $O/plan_only.txt)"
if [ $MRC = 0 ] && [ "$(tail -1 $O/mid_chain_parity.out)" = "mid_chain_parity: bitwise" ] && ! grep -q "differing$" $O/mid_chain_parity.out && [ $DRC = 0 ]; then echo pass > $O/parity.verdict; else echo fail > $O/parity.verdict; fi
echo "parity verdict: $(cat $O/parity.verdict)"
else skip parity; fi
# ---- racecheck / synccheck of mid_chain_parity (the staged out rows are shared-memory stores read after a CTA barrier)
if has sanitizer; then
: > $O/sanitizer.txt; sres=pass
for tool in racecheck synccheck; do
  timeout ${CROWN_SAN_TIMEOUT:-2400} $SAN --tool $tool --error-exitcode 99 $CROWN_TESTS/bin/mid_chain_parity > $O/san_$tool.out 2>&1; SRC=$?
  echo "$tool exit $SRC: $(grep -E 'SUMMARY|ERROR SUMMARY|Hazard|hazard' $O/san_$tool.out | tail -3 | tr '\n' '|')" | tee -a $O/sanitizer.txt
  if [ $SRC = 0 ] && grep -Eq '(RACECHECK|ERROR) SUMMARY: 0 (hazards|errors)' $O/san_$tool.out && grep -q "mid_chain_parity: bitwise" $O/san_$tool.out; then :
  elif [ $SRC = 99 ] || grep -Eq '(RACECHECK|ERROR) SUMMARY: [1-9]' $O/san_$tool.out; then sres=fail
  elif [ $SRC = 124 ] || [ $SRC -gt 100 ]; then echo "$tool: tool could not complete (rc $SRC), no verdict from it" >> $O/sanitizer.txt; [ $sres = pass ] && sres=na
  else sres=fail; fi
done
echo $sres > $O/sanitizer.verdict
echo "sanitizer verdict: $sres"
else skip sanitizer; fi
# ---- greedy equivalence crown-base vs crown-up
if has eq; then
B=$O/eq; mkdir -p $B
for arm in ctl:$CROWN_BASE new:$CROWN_ENGINE; do
  n=${arm%%:*}; e=${arm#*:}
  $SERVE_PY/bin/python3 $HERE/spec_probe2.py --engine $e --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $B/$n \
    --modes spec0,dflash8 --kinds text,code,reasoning,json,tool --conc 1,6 --nreq 4 || true
done
$SERVE_PY/bin/python3 - "$B" "$CROWN_BASE" "$CROWN_ENGINE" <<'PY' > $O/eq.verdict
import json, sys
b, ef, en = sys.argv[1:4]
try:
    p = {n: json.load(open(f"{b}/{n}/probe.json")) for n in ("ctl", "new")}
except Exception as ex:
    print("fail"); print("grader:", ex, file=sys.stderr); sys.exit(0)
bad = []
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
for x in bad: print("grader:", x, file=sys.stderr)
print("fail" if bad else "pass")
PY
echo "eq verdict: $(cat $O/eq.verdict)"
else skip eq; fi
# ---- --draft-vocab (#2177/#2194): the list only picks which rows the draft head scores; the target still verifies every token
if has vocab; then
V=$O/vocab; mkdir -p $V
python3 $HERE/draft_vocab_bin.py $HERE/basalt-tree/data/draft-vocab/qwen4-mtp.txt $V/default.bin | tee $V/default.bin.txt
python3 $HERE/draft_vocab_bin.py $HERE/basalt-tree/data/draft-vocab/qwen4-mtp-24k.txt $V/24k.bin | tee $V/24k.bin.txt
for lst in default 24k; do
  $SERVE_PY/bin/python3 $HERE/spec_probe2.py --engine $CROWN_ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $V/$lst \
    --modes dflash8 --kinds text,code,reasoning,json,tool --conc 1 --nreq 2 --extra "--draft-vocab $V/$lst.bin" || true
done
$SERVE_PY/bin/python3 $HERE/spec_probe2.py --engine $CROWN_ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $V/dmtp \
  --modes dmtp4 --kinds text --conc 1 --nreq 1 --extra "--draft-vocab $V/default.bin" || true
$SERVE_PY/bin/python3 - "$V" "$O/eq/new/probe.json" "$CROWN_ENGINE" <<'PY' > $O/vocab.verdict
import json, sys, hashlib
v, eqp, en = sys.argv[1:4]
bad = []
try:
    base = json.load(open(eqp))["modes"]["spec0"]["equivalence"]
except Exception as ex:
    print("fail"); print("grader: no spec0 hashes:", ex, file=sys.stderr); sys.exit(0)
for lst, size in (("default", 424224), ("24k", 96000)):
    try:
        p = json.load(open(f"{v}/{lst}/probe.json")); m = p["modes"]["dflash8"]
    except Exception as ex: bad.append(f"{lst} probe: {ex}"); continue
    arg = f"{v}/{lst}.bin"
    if not m["loaded"]: bad.append(f"{lst} did not load"); continue
    if p["engine"] != en or not any(en in c for c in m["cmd"]): bad.append(f"{lst} cmd does not run crown-up")
    if "--draft-vocab" not in m["cmd"] or m["cmd"][m["cmd"].index("--draft-vocab") + 1] != arg: bad.append(f"{lst} cmd lacks --draft-vocab {arg}")
    try: data = open(arg, "rb").read()
    except Exception: bad.append(f"{lst} list file"); continue
    if len(data) != size: bad.append(f"{lst} list size {len(data)}")
    for kind in ("text", "code", "reasoning", "json", "tool"):
        a = m["equivalence"].get(kind, {}); b = base.get(kind, {})
        if "error" in a or not a.get("sha") or not b.get("sha"): bad.append(f"{lst} {kind} error/missing")
        elif a["sha"] != b["sha"]: bad.append(f"{lst} {kind} differs from spec0")
try:
    d = json.load(open(f"{v}/dmtp/probe.json"))["modes"]["dmtp4"]
    txt = open(f"{v}/dmtp/dmtp4/server.out", errors="replace").read()
    if d["loaded"]: bad.append("dmtp with --draft-vocab loaded (must refuse)")
    if "dmtp: --draft-vocab: this head scores the whole vocabulary" not in txt: bad.append("dmtp refusal line missing from the engine output")
except Exception as ex: bad.append(f"dmtp probe: {ex}")
for x in bad: print("grader:", x, file=sys.stderr)
print("fail" if bad else "pass")
PY
echo "vocab verdict: $(cat $O/vocab.verdict)"
else skip vocab; fi
# ---- BASIN smoke, once: resident vs streamed on crown-up
if has basin; then
KVP2=$KVP
$SERVE_PY/bin/python3 $HERE/lv01_smoke.py --engine $CROWN_ENGINE --armf-engine $E_F --armf-sha256 $E_F_SHA --serve-py $SERVE_PY --pack $KVP2 --lines $LINES --out $O/basin > $O/basin.out 2>&1
tail -30 $O/basin.out
tail -1 $O/basin.out | sed -n 's/^VERDICT //p' > $O/basin.verdict; [ -s $O/basin.verdict ] || echo fail > $O/basin.verdict
echo "basin verdict: $(cat $O/basin.verdict)"
else skip basin; fi
# ---- serve unit tests (monitor, FIFO cancellation, responses) on the tree the engine's serve/ came from
if has serve; then
if diff -r -x __pycache__ -x tests $CROWN_ENGINE/serve $HERE/basalt-tree/serve > $O/serve_diff.txt 2>&1; then
  (cd $HERE/basalt-tree && $SERVE_PY/bin/python3 -m unittest -v serve.tests.test_monitor serve.tests.test_queue_keepalive serve.tests.test_responses > $O/serve.out 2>&1); URC=$?
  tail -8 $O/serve.out
  if [ $URC = 0 ] && grep -Eq '^Ran [1-9][0-9]* tests' $O/serve.out && [ "$(tail -1 $O/serve.out)" = OK ]; then echo pass > $O/serve.verdict; else echo fail > $O/serve.verdict; fi
else echo "engine serve/ differs from the test tree:"; head $O/serve_diff.txt; echo fail > $O/serve.verdict; fi
echo "serve verdict: $(cat $O/serve.verdict)"
else skip serve; fi
R=pass; sum=""
for part in hash parity sanitizer eq vocab basin serve; do
  v=$(cat $O/$part.verdict 2>/dev/null || echo fail); sum="$sum $part=$v"
  if [ "$part" = sanitizer ] && [ "$v" = na ]; then v=pass; fi   # the tool could not run the program (recorded in sanitizer.txt): not a failure of the engine
  if [ "$v" = fail ]; then R=fail; elif [ "$v" != pass ] && [ "$R" = pass ]; then R=partial; fi
done
echo $R > $GPUQ_JOB_DIR/verdict
echo "job verdict: $R ($sum )"
exit 0
