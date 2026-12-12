# CROWN release candidate Tier 0 (gpuq job on esnixi): basalt-crown-rc = crown-up + #2284 + crown-mem (CR-07 elastic memory, CR-08 prefix reuse).
# Reads $HERE/crown_rc.env: CROWN_ENGINE, CROWN_ENGINE_SHA256, CROWN_TESTS (crown-rc-tests), CROWN_UP, CROWN_UP_SHA256 (basalt-crown-up built from the same
# flake commit: the control for greedy identity). Files in $HERE (rsynced): spec_probe_crown.py, lv01_smoke.py, crown_allowed_tools.py, basalt-tree/ (git archive of
# basalt crown-rc: serve/). The c-suite and prefix parts run crown-mem's own job scripts (/var/lib/foxfire/crown/mem/jobs) as sub-jobs against crown-rc.
# Parts (each writes $O/<part>.verdict; the job verdict is pass only when every part is pass; a skipped part gives "partial"):
#   hash     engine, control, tests binaries sha256 gate
#   parity   mid_chain_parity, dec_moe_parity (bitwise lines), kv_stream_parity, kv_nvfp4_parity (exit status and the program's own final lines)
#   eq       greedy hashes crown-up (ctl) vs crown-rc (new) on the NVFP4 reference pack: spec0, dflash8; text,code,reasoning,json,tool; conc 1,6
#   pack     R0-dense-q8 (sha256 gate) loads with --kv nvfp4 and --kv int8 on crown-rc and answers with non-empty text at spec 0 (mtp3 and dflash8 are tried and recorded: the pack has no dflash2 section)
#   serve    lv01_smoke.py resident vs streamed (BASIN) on crown-rc
#   csuite   basin_matrix c-suite, native and dflash, pool 0 and pool 16384 (sub-jobs, verdict = their own verdict file)
#   prefix   CR-08 prefix reuse identity bench (sub-job)
#   pytest   serve.tests.test_responses from the basalt tree (serve/ must equal the engine's)
#   live     crown_allowed_tools.py live /v1/responses allowed_tools request
HERE=/var/lib/foxfire/crown/rc/jobs
. $HERE/crown_rc.env
STEPS=${CROWN_STEPS:-hash,parity,eq,pack,serve,csuite,prefix,pytest,live}
LINES=${CROWN_LINES:-1800}
MEMJ=/var/lib/foxfire/crown/mem/jobs
R0Q8=/var/lib/foxfire/packs-candidates/crown-acc/R0-dense-q8.basalt
R0Q8_SHA=def0a9161a3766cfaf92e0ccdc69d4c8b02c78b4438d3c3912bc11ddde0389c8
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
O=/var/lib/foxfire/crown/rc/run-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
has() { [[ ,$STEPS, == *,$1,* ]]; }
skip() { echo skipped > $O/$1.verdict; echo "$1 skipped (STEPS=$STEPS)"; }
# ---- hash gate
got=$(sha256sum $CROWN_ENGINE/bin/basalt | cut -d" " -f1)
gotu=$(sha256sum $CROWN_UP/bin/basalt | cut -d" " -f1)
if [ "$got" != "$CROWN_ENGINE_SHA256" ] || [ "$gotu" != "$CROWN_UP_SHA256" ]; then echo "engine hash mismatch: crown-rc $got crown-up $gotu" | tee $O/hash.txt; exit 2; fi
echo "crown-rc $CROWN_ENGINE sha256 $got; crown-up (control) $CROWN_UP sha256 $gotu" | tee $O/hash.txt
for t in mid_chain_parity dec_moe_parity kv_stream_parity kv_nvfp4_parity; do
  [ -x $CROWN_TESTS/bin/$t ] || { echo "missing $CROWN_TESTS/bin/$t" | tee -a $O/hash.txt; exit 2; }
  echo "$t sha256 $(sha256sum $CROWN_TESTS/bin/$t | cut -d' ' -f1)" | tee -a $O/hash.txt
done
echo pass > $O/hash.verdict
# ---- GPU parity programs
if has parity; then
PBAD=0
$CROWN_TESTS/bin/mid_chain_parity > $O/mid_chain_parity.out 2>&1; rc=$?
echo "mid_chain_parity exit $rc"; tail -3 $O/mid_chain_parity.out
[ $rc = 0 ] && [ "$(tail -1 $O/mid_chain_parity.out)" = "mid_chain_parity: bitwise" ] && ! grep -q "differing$" $O/mid_chain_parity.out || PBAD=1
for mode in --nvfp4 --a3b; do
  $CROWN_TESTS/bin/dec_moe_parity $mode > $O/dec_moe_parity$mode.out 2>&1; rc=$?
  echo "dec_moe_parity $mode exit $rc"; tail -2 $O/dec_moe_parity$mode.out
  [ $rc = 0 ] && [ "$(tail -1 $O/dec_moe_parity$mode.out)" = "dec_moe_parity: all bitwise equal" ] && ! grep -q DIFFERS $O/dec_moe_parity$mode.out || PBAD=1
done
$CROWN_TESTS/bin/kv_stream_parity > $O/kv_stream_parity.out 2>&1; rc=$?
echo "kv_stream_parity exit $rc"; tail -12 $O/kv_stream_parity.out
$SERVE_PY/bin/python3 - $O/kv_stream_parity.out $rc <<'PY' || PBAD=1
import re, sys
t = open(sys.argv[1]).read(); rc = int(sys.argv[2])
need = [r"nvfp4: \d+ batches.*, 0 failures", r"nvfp4 ring restore: identical", r"nvfp4 ring save: identical",
        r"nvfp4 rejected tail round 0 \(speculative\): identical", r"nvfp4 rejected tail round 1 \(overwritten\): identical",
        r"segments nvfp4: \d+ windows.*; 0 failures", r"nvfp4 union: \d+ rounds of 8 rows.*overflow 0, 0 failures",
        r"q4_0 union: \d+ rounds of 8 rows.*overflow 0, 0 failures", r"segments int8: \d+ windows.*; 0 failures"]
sys.exit(0 if rc == 0 and t.rstrip().endswith("PASS") and all(re.search(p, t) for p in need) and "DIFFERS" not in t else 1)
PY
$CROWN_TESTS/bin/kv_nvfp4_parity > $O/kv_nvfp4_parity.out 2>&1; rc=$?
echo "kv_nvfp4_parity exit $rc"; tail -5 $O/kv_nvfp4_parity.out
[ $rc = 0 ] && ! grep -q DIFFERS $O/kv_nvfp4_parity.out && ! grep -Eq "[1-9][0-9]* failures" $O/kv_nvfp4_parity.out || PBAD=1
[ $PBAD = 0 ] && echo pass > $O/parity.verdict || echo fail > $O/parity.verdict
echo "parity verdict: $(cat $O/parity.verdict)"
else skip parity; fi
# ---- greedy equivalence crown-up vs crown-rc
if has eq; then
B=$O/eq; mkdir -p $B
for arm in ctl:$CROWN_UP new:$CROWN_ENGINE; do
  n=${arm%%:*}; e=${arm#*:}
  $SERVE_PY/bin/python3 $HERE/spec_probe_crown.py --engine $e --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $B/$n \
    --modes spec0,dflash8 --kinds text,code,reasoning,json,tool --conc 1,6 --nreq 4 || true
done
$SERVE_PY/bin/python3 - "$B" "$CROWN_UP" "$CROWN_ENGINE" <<'PY' > $O/eq.verdict
import json, sys
sys.path.insert(0, "/var/lib/foxfire/crown/rc/jobs"); import identity_guard as guard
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
        if not any("session is up (engine 0.7.2)" in l for l in (m.get("engine_lines") or [])): bad.append(f"{n} {mode} engine log lacks its session line")
    m = p[n]["modes"].get("dflash8") or {}
    if not (m.get("windows") or 0) > 0 or m.get("acc_pct") is None: bad.append(f"{n} dflash8 shows no speculative windows (acc= lines)")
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
# ---- R0-dense-q8 pack load at both KV profiles
if has pack; then
gp=$(sha256sum $R0Q8 | cut -d" " -f1)
if [ "$gp" != "$R0Q8_SHA" ]; then echo "pack hash mismatch: $gp" | tee $O/pack.txt; echo fail > $O/pack.verdict
else
echo "pack $R0Q8 sha256 $gp" | tee $O/pack.txt
for kv in nvfp4 int8; do
  $SERVE_PY/bin/python3 $HERE/spec_probe_crown.py --engine $CROWN_ENGINE --serve-py $SERVE_PY --pack $R0Q8 --prof $PROF --out $O/pack-$kv \
    --modes spec0,mtp3,dflash8 --kinds text,code --conc 1 --nreq 2 --extra "--kv $kv" || true
done
$SERVE_PY/bin/python3 - "$O" <<'PY' > $O/pack.verdict
import json, sys
o = sys.argv[1]; bad = []
for kv in ("nvfp4", "int8"):
    try: p = json.load(open(f"{o}/pack-{kv}/probe.json"))
    except Exception as ex: bad.append(f"{kv}: {ex}"); continue
    for mode in ("spec0", "mtp3", "dflash8"):
        m = p["modes"].get(mode)
        # the pack's own sections decide which drafters exist (R0-dense-q8 has no dflash2 section: the engine says so); only spec0 is required, the others are recorded
        if not m or not m["loaded"]:
            if mode == "spec0": bad.append(f"{kv} spec0 not loaded")
            else: print(f"note: {kv} {mode} not loaded (see {o}/pack-{kv}/{mode}/server.out)", file=sys.stderr)
            continue
        print(f"note: {kv} {mode} loaded", file=sys.stderr)
        cmd = m["cmd"]
        if "--kv" not in cmd or cmd[len(cmd) - 1 - cmd[::-1].index("--kv") + 1] != kv: bad.append(f"{kv} {mode} last --kv is not {kv}")
        for kind in ("text", "code"):
            e = m["equivalence"].get(kind, {})
            if "error" in e or not e.get("sha") or not (e.get("completion_tokens") or 0) > 0 or not e.get("head", "").strip(): bad.append(f"{kv} {mode} {kind} empty or error")
for x in bad: print("grader:", x, file=sys.stderr)
print("fail" if bad else "pass")
PY
fi
echo "pack verdict: $(cat $O/pack.verdict)"
else skip pack; fi
# ---- resident vs streamed
if has serve; then
$SERVE_PY/bin/python3 $HERE/lv01_smoke.py --engine $CROWN_ENGINE --armf-engine $CROWN_UP --armf-sha256 $CROWN_UP_SHA256 --serve-py $SERVE_PY --pack $KVP --lines $LINES --out $O/serve > $O/serve.out 2>&1
tail -45 $O/serve.out
tail -1 $O/serve.out | sed -n 's/^VERDICT //p' > $O/serve.verdict; [ -s $O/serve.verdict ] || echo fail > $O/serve.verdict
echo "serve verdict: $(cat $O/serve.verdict)"
else skip serve; fi
# ---- crown-mem sub-jobs against crown-rc (each is crown-mem's own script, graded by its own verdict file)
sub() {  # sub NAME ENV... : run a crown-mem job script with its own GPUQ_JOB_DIR, print the lines it greps
  local name=$1 script=$2; shift 2
  mkdir -p $O/sub-$name; env GPUQ_JOB_DIR=$O/sub-$name CROWN_ENV=$HERE/crown_rc.env "$@" bash $MEMJ/$script > $O/sub-$name/stdout 2>&1
  grep -E "^CASE|^VERDICT|^MODE|job verdict" $O/sub-$name/stdout | tail -40; cat $O/sub-$name/verdict 2>/dev/null || echo fail
}
if has csuite; then
CS=pass
for cfg in native:0 native:16384 dflash:0 dflash:16384; do
  m=${cfg%%:*}; pm=${cfg#*:}
  v=$(sub c-$m-$pm job_crown_mem_c.sh MODE=$m POOL_MIB=$pm TAG=rc-$m-pool$pm | tail -1); echo "csuite $m pool $pm: $v"
  [ "$v" = pass ] || CS=fail
done
echo $CS > $O/csuite.verdict; echo "csuite verdict: $CS"
else skip csuite; fi
if has prefix; then
v=$(sub prefix job_crown_mem_prefix_bench.sh TAG=rc-bench | tail -1); echo "prefix verdict: $v"
echo $v > $O/prefix.verdict
else skip prefix; fi
# ---- serve unit tests (mock engine) on the tree the engine's serve/ came from
if has pytest; then
if diff -r -x __pycache__ -x tests $CROWN_ENGINE/serve $HERE/basalt-tree/serve > $O/serve_diff.txt 2>&1; then
  (cd $HERE/basalt-tree && $SERVE_PY/bin/python3 -m unittest -v serve.tests.test_responses > $O/pytest.out 2>&1); URC=$?
  tail -8 $O/pytest.out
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
for part in hash parity eq pack serve csuite prefix pytest live; do
  v=$(cat $O/$part.verdict 2>/dev/null || echo fail); sum="$sum $part=$v"
  if [ "$v" = fail ]; then R=fail; elif [ "$v" != pass ] && [ "$R" = pass ]; then R=partial; fi
done
echo $R > $GPUQ_JOB_DIR/verdict
echo "job verdict: $R ($sum )"
exit 0
