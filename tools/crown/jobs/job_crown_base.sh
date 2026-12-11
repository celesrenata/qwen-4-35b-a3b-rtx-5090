# CROWN base Tier 0 (gpuq job on esnixi). Reads $HERE/crown_base.env (CROWN_ENGINE, CROWN_ENGINE_SHA256, CROWN_TESTS) and the files rsynced into $HERE:
#   lv01_smoke.py, crown_allowed_tools.py, spec_probe2.py (/var/lib/foxfire/overclock), basalt-tree/serve (git archive of the basalt crown-up commit).
# Parts (each writes $O/<part>.verdict; the job verdict is pass only when all five are pass):
#   hash    engine and tests binaries sha256 gate
#   parity  kv_stream_parity: exit status AND its own "N failures" lines (the job_lv01_smoke.sh must-match list)
#   serve   lv01_smoke.py: resident vs streamed, arm F bytes, hostalloc failure, bypass, wide-window refusal (reads the engine's own lines)
#   eq      spec_probe2.py greedy equivalence arm F (ctl) vs crown-base (new): modes spec0,dflash8, kinds text,code,reasoning,json,tool, conc 1,6;
#           the grader reads each probe's recorded server cmd and the response hashes (job_lv00_eq.sh grader)
#   pytest  serve/tests/test_responses.py (unittest, mock engine) from the basalt tree, whose serve/ must equal the engine's serve/;
#   live    crown_allowed_tools.py: a live /v1/responses allowed_tools request against the engine
HERE=/var/lib/foxfire/crown/base/jobs
. $HERE/crown_base.env
STEPS=${CROWN_STEPS:-hash,parity,serve,eq,pytest,live}   # a skipped part makes the verdict "partial" (never "pass")
LINES=${CROWN_LINES:-1800}   # ~31K-token prompts: more than the 20,480 hot cells, so batch windows must gather from RAM
E_F=/nix/store/7yi0zzqvnbqyqcbnhn8z6hsjzn885gpq-basalt-qwen4-as06-f-0.7.2
E_F_SHA=dcf154e893d83193d1327252237d97392bad4ccd2055e0b9dd3a441086f3c619
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
O=/var/lib/foxfire/crown/base/run-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
has() { [[ ,$STEPS, == *,$1,* ]]; }
skip() { echo skipped > $O/$1.verdict; echo "$1 skipped (STEPS=$STEPS)"; }

# ---- hash gate
got=$(sha256sum $CROWN_ENGINE/bin/basalt | cut -d" " -f1)
gotf=$(sha256sum $E_F/bin/basalt | cut -d" " -f1)
if [ "$got" != "$CROWN_ENGINE_SHA256" ] || [ "$gotf" != "$E_F_SHA" ]; then echo "engine hash mismatch: crown $got arm F $gotf" | tee $O/hash.txt; exit 2; fi
echo "engine $CROWN_ENGINE sha256 $got; arm F $E_F sha256 $gotf" | tee $O/hash.txt
echo pass > $O/hash.verdict

# ---- BASIN parity
if has parity; then
PAR=$(ls $CROWN_TESTS/bin/kv_stream_parity 2>/dev/null | head -1)
echo "parity binary: $PAR sha256 $(sha256sum $PAR | cut -d' ' -f1)" | tee -a $O/hash.txt
$PAR > $O/parity.out 2>&1; PRC=$?
echo "parity exit $PRC"; tail -30 $O/parity.out
$SERVE_PY/bin/python3 - $O/parity.out $PRC <<'PY' > $O/parity.verdict
import re, sys
t = open(sys.argv[1]).read(); rc = int(sys.argv[2])
need = [r"nvfp4: \d+ batches.*, 0 failures", r"nvfp4 ring restore: identical", r"nvfp4 ring save: identical",
        r"nvfp4 rejected tail round 0 \(speculative\): identical", r"nvfp4 rejected tail round 1 \(overwritten\): identical",
        r"segments nvfp4: \d+ windows.*; 0 failures", r"nvfp4 union: \d+ rounds of 8 rows.*overflow 0, 0 failures",
        r"q4_0 union: \d+ rounds of 8 rows.*overflow 0, 0 failures", r"segments int8: \d+ windows.*; 0 failures"]
ok = rc == 0 and t.rstrip().endswith("PASS") and all(re.search(p, t) for p in need) and "DIFFERS" not in t
print("pass" if ok else "fail")
PY
echo "parity verdict: $(cat $O/parity.verdict)"
else skip parity; fi

# ---- resident vs streamed
if has serve; then
$SERVE_PY/bin/python3 $HERE/lv01_smoke.py --engine $CROWN_ENGINE --armf-engine $E_F --armf-sha256 $E_F_SHA --serve-py $SERVE_PY --pack $KVP --lines $LINES --out $O/serve > $O/serve.out 2>&1
tail -45 $O/serve.out
tail -1 $O/serve.out | sed -n 's/^VERDICT //p' > $O/serve.verdict; [ -s $O/serve.verdict ] || echo fail > $O/serve.verdict
echo "serve verdict: $(cat $O/serve.verdict)"
else skip serve; fi

# ---- greedy equivalence with arm F
if has eq; then
B=$O/eq; mkdir -p $B
for arm in ctl:$E_F new:$CROWN_ENGINE; do
  n=${arm%%:*}; e=${arm#*:}
  $SERVE_PY/bin/python3 $HERE/spec_probe2.py --engine $e --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $B/$n \
    --modes spec0,dflash8 --kinds text,code,reasoning,json,tool --conc 1,6 --nreq 4 || true
done
$SERVE_PY/bin/python3 - "$B" "$E_F" "$CROWN_ENGINE" <<'PY' > $O/eq.verdict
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

# ---- serve unit tests (mock engine) on the tree the engine's serve/ came from
if has pytest; then
if diff -r -x __pycache__ -x tests $CROWN_ENGINE/serve $HERE/basalt-tree/serve > $O/serve_diff.txt 2>&1; then
  (cd $HERE/basalt-tree && $SERVE_PY/bin/python3 -m unittest -v serve.tests.test_responses > $O/pytest.out 2>&1); URC=$?
  tail -8 $O/pytest.out
  # the runner's own summary: "Ran N tests" and a final "OK", no skips beyond what the file declares
  if [ $URC = 0 ] && grep -Eq '^Ran [1-9][0-9]* tests' $O/pytest.out && [ "$(tail -1 $O/pytest.out)" = OK ]; then echo pass > $O/pytest.verdict; else echo fail > $O/pytest.verdict; fi
else echo "engine serve/ differs from the test tree:"; head $O/serve_diff.txt; echo fail > $O/pytest.verdict; fi
echo "pytest verdict: $(cat $O/pytest.verdict)"
else skip pytest; fi

# ---- live allowed_tools request
if has live; then
$SERVE_PY/bin/python3 $HERE/crown_allowed_tools.py --engine $CROWN_ENGINE --serve-py $SERVE_PY --pack $KVP --out $O/live > $O/live.out 2>&1
tail -30 $O/live.out
tail -1 $O/live.out | sed -n 's/^VERDICT //p' > $O/live.verdict; [ -s $O/live.verdict ] || echo fail > $O/live.verdict
echo "live verdict: $(cat $O/live.verdict)"
else skip live; fi

R=pass; sum=""
for part in hash parity serve eq pytest live; do
  v=$(cat $O/$part.verdict 2>/dev/null || echo fail); sum="$sum $part=$v"
  if [ "$v" = fail ]; then R=fail; elif [ "$v" != pass ] && [ "$R" = pass ]; then R=partial; fi
done
echo $R > $GPUQ_JOB_DIR/verdict
echo "job verdict: $R ($sum )"
exit 0
