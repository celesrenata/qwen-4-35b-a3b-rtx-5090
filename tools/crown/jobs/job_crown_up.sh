# CROWN FEAT-003 validation (gpuq job on esnixi): crown-up (crown-base + #2252 #2219 #2253 #2251 #2177 #2194 #2230 #2232) against crown-base.
# Reads $HERE/crown_up.env (CROWN_BASE, CROWN_BASE_SHA256, CROWN_ENGINE, CROWN_ENGINE_SHA256, CROWN_TESTS) and the files rsynced into $HERE:
#   spec_probe_crown.py (tools/crown, spec_probe2.py plus the `windows` and `engine_lines` fields), lv01_smoke.py, draft_vocab_bin.py, basalt-tree/ (git archive of the basalt crown-up commit: serve/, data/draft-vocab/).
# Parts (each writes $O/<part>.verdict; the job verdict is pass only when every part is pass; no part may be skipped):
#   hash      engine, base and tests binaries sha256 gate
#   parity    mid_chain_parity (#2230) and dec_moe_parity (#2232): exit status AND each program's own final line
#   sanitizer mid_chain_parity under the CUDA 13.3 compute-sanitizer synccheck: the tool's summary and the program's own parity lines
#   eq        spec_probe2.py greedy equivalence crown-base (ctl) vs crown-up (new): modes spec0,dflash8, kinds text,code,reasoning,json,tool, conc 1,6
#   vocab     crown-up dflash8 with --draft-vocab (default list, 24K list): loads, every kind's greedy hash equals crown-up spec0's;
#   basin     lv01_smoke.py resident vs streamed on crown-up (arm F bytes comparison as in the base job)
#   perf      native decode probe (spec0, conc 1, text), two rounds of crown-base / crown-up without #2230 / crown-up; recorded, not gated
#   serve     serve/tests test_monitor + test_queue_keepalive (FIFO cancellation) + test_responses from the basalt tree, whose serve/ must equal the engine's
HERE=/var/lib/foxfire/crown/up/jobs
. $HERE/crown_up.env
STEPS=${CROWN_STEPS:-hash,parity,sanitizer,eq,vocab,basin,perf,serve}   # a skipped part makes the verdict "partial" (never "pass")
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
# the engines' own words about themselves: --help names --draft-vocab only in crown-up (#2177), and is read from the binary the probes run
for k in base up; do e=$CROWN_BASE; [ $k = up ] && e=$CROWN_ENGINE
  $e/bin/basalt --help > $O/help_$k.txt 2>&1; echo "help $k: $(grep -c -- '--draft-vocab' $O/help_$k.txt) lines name --draft-vocab" | tee -a $O/hash.txt; done
if has perf; then
  gotn=$(sha256sum $CROWN_NO2230/bin/basalt | cut -d" " -f1)
  [ "$gotn" = "$CROWN_NO2230_SHA256" ] || { echo "engine hash mismatch: crown-up-no2230 $gotn" | tee -a $O/hash.txt; exit 2; }
  echo "crown-up-no2230 $CROWN_NO2230 sha256 $gotn" | tee -a $O/hash.txt
fi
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
# ---- synccheck of mid_chain_parity (1 iteration). Under the tool the program runs every parity section and then stops in its
# bench section ("Q6_K triple"), the same with and without #2230 (job 20261211-074908-crown-up-san), so the grade reads the tool's
# own summary and the program's own parity lines up to there: 0 synccheck errors, at least 30 "differing bytes" lines, all of them 0,
# and every in-place line 0. racecheck is not in this job: it does not finish in 3000 s on either arm, and its hazards are the slot
# ring's bulk copies (UBLKCP, completion through the mbarrier) against the LDS reads after the mbarrier wait, present without #2230 too.
if has sanitizer; then
timeout ${CROWN_SAN_TIMEOUT:-1200} $SAN --tool synccheck $CROWN_TESTS/bin/mid_chain_parity 1 > $O/san_synccheck.out 2>&1; SRC=$?
nd=$(grep -c "differing bytes, T-prefix" $O/san_synccheck.out); nz=$(grep "differing bytes, T-prefix" $O/san_synccheck.out | grep -vc " 0 differing bytes, T-prefix 0$")
ni=$(grep -c "in place, one row: 0 differing state/history floats vs the commit, 0 differing output bytes" $O/san_synccheck.out); nib=$(grep "in place, one row" $O/san_synccheck.out | grep -vc ": 0 differing state/history floats vs the commit, 0 differing output bytes")
echo "synccheck rc $SRC: $(grep 'ERROR SUMMARY' $O/san_synccheck.out) parity lines $nd (nonzero $nz), in-place $ni (nonzero $nib)" | tee $O/sanitizer.txt
if grep -q "ERROR SUMMARY: 0 errors" $O/san_synccheck.out && [ $nd -ge 30 ] && [ $nz = 0 ] && [ $ni -ge 1 ] && [ $nib = 0 ]; then echo pass > $O/sanitizer.verdict; else echo fail > $O/sanitizer.verdict; fi
echo "sanitizer verdict: $(cat $O/sanitizer.verdict)"
else skip sanitizer; fi
# ---- greedy equivalence crown-base vs crown-up
if has eq; then
B=$O/eq; mkdir -p $B
for arm in ctl:$CROWN_BASE new:$CROWN_ENGINE; do
  n=${arm%%:*}; e=${arm#*:}
  $SERVE_PY/bin/python3 $HERE/spec_probe_crown.py --engine $e --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $B/$n \
    --modes spec0,dflash8 --kinds text,code,reasoning,json,tool --conc 1,6 --nreq 4 || true
done
$SERVE_PY/bin/python3 - "$B" "$CROWN_BASE" "$CROWN_ENGINE" "$O" <<'PY' > $O/eq.verdict
import json, sys
b, ef, en, o = sys.argv[1:5]
try:
    p = {n: json.load(open(f"{b}/{n}/probe.json")) for n in ("ctl", "new")}
except Exception as ex:
    print("fail"); print("grader:", ex, file=sys.stderr); sys.exit(0)
bad = []
# identity from the engines' own output: crown-up's --help names --draft-vocab, crown-base's does not; each server's engine log says
# "session is up (engine 0.7.2)"; without the flag neither engine logs a "draft vocabulary:" line; dflash8 requests carried acc= lines
hl = {n: open(f"{o}/help_{k}.txt", errors="replace").read() for n, k in (("ctl", "base"), ("new", "up"))}
if "--draft-vocab" in hl["ctl"]: bad.append("crown-base help names --draft-vocab")
if "--draft-vocab" not in hl["new"]: bad.append("crown-up help does not name --draft-vocab")
for n, eng in (("ctl", ef), ("new", en)):
    if p[n]["engine"] != eng: bad.append(f"{n} engine")
    for mode in ("spec0", "dflash8"):
        m = p[n]["modes"].get(mode)
        if not m or not m["loaded"]: bad.append(f"{n} {mode} not loaded"); continue
        if not any(eng in c for c in m["cmd"]): bad.append(f"{n} {mode} cmd does not run {eng}")
        el = m.get("engine_lines") or []
        if not any("session is up (engine 0.7.2)" in l for l in el): bad.append(f"{n} {mode} engine log lacks its session line")
        if any("draft vocabulary:" in l for l in el): bad.append(f"{n} {mode} logs a draft vocabulary without --draft-vocab")
    m = p[n]["modes"].get("dflash8") or {}
    if not (m.get("windows") or 0) > 0 or m.get("acc_pct") is None: bad.append(f"{n} dflash8 shows no speculative windows (acc= lines)")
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
  $SERVE_PY/bin/python3 $HERE/spec_probe_crown.py --engine $CROWN_ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $V/$lst \
    --modes dflash8 --kinds text,code,reasoning,json,tool --conc 1 --nreq 2 --extra "--draft-vocab $V/$lst.bin" || true
done
$SERVE_PY/bin/python3 - "$V" "$O/eq/new/probe.json" "$CROWN_ENGINE" <<'PY' > $O/vocab.verdict
import json, sys, hashlib
v, eqp, en = sys.argv[1:4]
bad = []
try:
    base = json.load(open(eqp))["modes"]["spec0"]["equivalence"]
except Exception as ex:
    print("fail"); print("grader: no spec0 hashes:", ex, file=sys.stderr); sys.exit(0)
# the engine's own lines: "draft vocabulary: <ids> tokens from <the --draft-vocab file>" (read from the flag) and "draft head over <n> listed
# tokens" (what the head scores; the default list logs 40282 whether or not the flag is given, so the first line is the proof of the flag)
for lst, size, ids, head in (("default", 424224, 106056, 40282), ("24k", 96000, 24000, 24000)):
    try:
        p = json.load(open(f"{v}/{lst}/probe.json")); m = p["modes"]["dflash8"]
    except Exception as ex: bad.append(f"{lst} probe: {ex}"); continue
    arg = f"{v}/{lst}.bin"
    if not m["loaded"]: bad.append(f"{lst} did not load"); continue
    if p["engine"] != en or not any(en in c for c in m["cmd"]): bad.append(f"{lst} cmd does not run crown-up")
    if "--draft-vocab" not in m["cmd"] or m["cmd"][m["cmd"].index("--draft-vocab") + 1] != arg: bad.append(f"{lst} cmd lacks --draft-vocab {arg}")
    el = m.get("engine_lines") or []
    if not any(l.endswith(f"basalt generate: draft vocabulary: {ids} tokens from {arg}") or f"draft vocabulary: {ids} tokens from {arg}" in l for l in el): bad.append(f"{lst} engine does not log 'draft vocabulary: {ids} tokens from {arg}'")
    if not any(f"draft head over {head} listed tokens" in l for l in el): bad.append(f"{lst} engine does not log 'draft head over {head} listed tokens'")
    if not any("session is up (engine 0.7.2)" in l for l in el): bad.append(f"{lst} engine log lacks its session line")
    # speculation ran: windows with acc= on the server's done lines, a positive acceptance and more than one token per window
    if not (m.get("windows") or 0) > 0 or not (m.get("acc_pct") or 0) > 0 or not (m.get("tokens_per_window") or 0) > 1.0:
        bad.append(f"{lst} no speculative windows (windows {m.get('windows')}, acc {m.get('acc_pct')}, dl {m.get('tokens_per_window')})")
    try: data = open(arg, "rb").read()
    except Exception: bad.append(f"{lst} list file"); continue
    if len(data) != size: bad.append(f"{lst} list size {len(data)}")
    for kind in ("text", "code", "reasoning", "json", "tool"):
        a = m["equivalence"].get(kind, {}); b = base.get(kind, {})
        if "error" in a or not a.get("sha") or not b.get("sha"): bad.append(f"{lst} {kind} error/missing")
        elif a["sha"] != b["sha"]: bad.append(f"{lst} {kind} differs from spec0")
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
# ---- native decode probe (spec0, conc 1, text): crown-base vs crown-up without #2230 vs crown-up, two rounds, alternating. A probe, not a
# throughput matrix: the numbers go to perf.txt and the docs; the verdict only says every run loaded and measured.
if has perf; then
P=$O/perf; mkdir -p $P
for round in 1 2; do for arm in base:$CROWN_BASE no2230:$CROWN_NO2230 up:$CROWN_ENGINE; do
  n=${arm%%:*}; e=${arm#*:}
  $SERVE_PY/bin/python3 $HERE/spec_probe_crown.py --engine $e --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $P/$n-$round \
    --modes spec0 --kinds text --conc 1 --nreq 8 || true
done; done
$SERVE_PY/bin/python3 - "$P" "$CROWN_BASE" "$CROWN_NO2230" "$CROWN_ENGINE" <<'PY' > $O/perf.verdict
import json, sys, statistics
p, *eng = sys.argv[1:5]
bad = []; rows = {}
for n, e in zip(("base", "no2230", "up"), eng):
    for r in (1, 2):
        try:
            j = json.load(open(f"{p}/{n}-{r}/probe.json")); m = j["modes"]["spec0"]
            if j["engine"] != e or not m["loaded"] or not any(e in c for c in m["cmd"]): bad.append(f"{n}-{r} engine/loaded")
            c = [x for x in m["cells"] if x.get("conc") == 1 and "aggregate_tok_s" in x]
            if not c: bad.append(f"{n}-{r} no cell"); continue
            rows.setdefault(n, []).append(c[0]["aggregate_tok_s"])
        except Exception as ex: bad.append(f"{n}-{r}: {ex}")
with open(p + "/../perf.txt", "w") as f:
    for n, v in rows.items(): f.write(f"{n} spec0 c1 text tok/s {v} mean {statistics.mean(v):.1f}\n")
for x in bad: print("grader:", x, file=sys.stderr)
print("fail" if bad else "pass")
PY
cat $O/perf.txt; echo "perf verdict: $(cat $O/perf.verdict)"
else skip perf; fi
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
for part in hash parity sanitizer eq vocab basin perf serve; do
  v=$(cat $O/$part.verdict 2>/dev/null || echo fail); sum="$sum $part=$v"
  if [ "$v" = fail ]; then R=fail; elif [ "$v" != pass ] && [ "$R" = pass ]; then R=partial; fi
done
echo $R > $GPUQ_JOB_DIR/verdict
echo "job verdict: $R ($sum )"
exit 0
