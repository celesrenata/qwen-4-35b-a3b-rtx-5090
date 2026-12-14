# CROWN CR-02B Tier 0 (gpuq job on esnixi): the NVFP4 F6 KV writer policy, no corpus and no capacity sweep. Reads $HERE/f6.env:
#   BASE_ENGINE, BASE_ENGINE_SHA256, BASE_TESTS (the crown-mem final, crown-final.env), F6_ENGINE, F6_ENGINE_SHA256, F6_TESTS (basalt-crown-f6 and -tests).
# Parts (each writes $O/<part>.verdict from the program's exit status AND its own output lines, never from file names):
#   f6_parity   kv_nvfp4_f6_parity: F0..F3 bytes of the step, batch and host-copy paths vs the CPU F6 contract, the unchanged gather decodes them
#   nvfp4_same  kv_nvfp4_parity of the F6 build and of the base: both pass, and their output equals line for line (timings aside): F0 is the base writer
#   stream      kv_stream_parity of the F6 build: its own sections plus the f6 section (streamed vs resident bitwise under F1, F2, F3)
#   eq          greedy equivalence by spec_probe2 (spec0 and dflash8 = speculative verification; text,code,reasoning,json,tool): F6 engine with the default
#               policy against the base engine, 10 hashes equal (F0 byte identical); the F3 arm must load, run the flag and finish (its hashes are reported, not compared)
#   basin       basin_matrix i01/i02 identity cases (resident vs tiered servers) on the F6 engine with BASALT_QWEN4_KV_F6=kv in every server's environment
HERE=${F6_HERE:-/var/lib/foxfire/crown/f6/jobs}
. $HERE/f6.env
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
O=/var/lib/foxfire/crown/f6/tier0-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
for p in "$BASE_ENGINE $BASE_ENGINE_SHA256" "$F6_ENGINE $F6_ENGINE_SHA256"; do
  set -- $p
  got=$(sha256sum $1/bin/basalt | cut -d" " -f1)
  [ "$got" = "$2" ] || { echo "engine hash mismatch: $1 $got != $2" | tee $O/hash.txt; exit 2; }
  echo "engine $1 sha256 $got" | tee -a $O/hash.txt
done
for t in kv_nvfp4_f6_parity kv_nvfp4_parity kv_stream_parity; do echo "tests $t sha256 $(sha256sum $F6_TESTS/bin/$t | cut -d' ' -f1)" | tee -a $O/hash.txt; done
echo "base tests kv_nvfp4_parity sha256 $(sha256sum $BASE_TESTS/bin/kv_nvfp4_parity | cut -d' ' -f1)" | tee -a $O/hash.txt
run() { name=$1; shift; echo "== $name"; timeout 5400 "$@" > $O/$name.out 2>&1; echo $? > $O/$name.rc; echo "$name exit $(cat $O/$name.rc)"; tail -6 $O/$name.out; }
# grade NAME REGEX... : exit 0, no FAIL or DIFFERS line, every REGEX present in the output
grade() {
  name=$1; shift
  ok=1; [ "$(cat $O/$name.rc)" = 0 ] || ok=0
  if grep -Eq "FAIL|DIFFERS" $O/$name.out; then ok=0; grep -E "FAIL|DIFFERS" $O/$name.out | head -5; fi
  for re in "$@"; do grep -Eq "$re" $O/$name.out || { ok=0; echo "$name: missing line /$re/"; }; done
  [ $ok = 1 ] && echo pass > $O/$name.verdict || echo fail > $O/$name.verdict
  echo "$name verdict: $(cat $O/$name.verdict)"
}
run f6_parity $F6_TESTS/bin/kv_nvfp4_f6_parity
grade f6_parity "^F0 \(K native, V native\): 0 byte mismatches, 0 decode mismatches" "^F1 \(K f6, V native\): 0 byte mismatches, 0 decode mismatches" \
  "^F2 \(K native, V f6\): 0 byte mismatches, 0 decode mismatches" "^F3 \(K f6, V f6\): 0 byte mismatches, 0 decode mismatches" "ALL TESTS PASSED SUCCESSFULLY"
run nvfp4_f6build $F6_TESTS/bin/kv_nvfp4_parity
run nvfp4_base $BASE_TESTS/bin/kv_nvfp4_parity
ok=1
for n in nvfp4_f6build nvfp4_base; do
  [ "$(cat $O/$n.rc)" = 0 ] && grep -q "=== kv_nvfp4_parity: ALL TESTS PASSED SUCCESSFULLY! ===" $O/$n.out && ! grep -q FAIL $O/$n.out || ok=0
  grep -v "us/call" $O/$n.out > $O/$n.stable
done
cmp -s $O/nvfp4_f6build.stable $O/nvfp4_base.stable || { ok=0; diff $O/nvfp4_base.stable $O/nvfp4_f6build.stable | head; }
[ $ok = 1 ] && echo pass > $O/nvfp4_same.verdict || echo fail > $O/nvfp4_same.verdict
echo "nvfp4_same verdict: $(cat $O/nvfp4_same.verdict)"
run kv_stream_parity $F6_TESTS/bin/kv_stream_parity
grade kv_stream_parity "PASS$" "nvfp4 ring restore: identical" "nvfp4 ring save: identical" "segments nvfp4: [0-9]+ windows.*; 0 failures" "nvfp4 union: [0-9]+ rounds of 8 rows.*overflow 0, 0 failures"
nf6=$(grep -c "^--- F6 writer policy F[123] ---$" $O/kv_stream_parity.out); nrr=$(grep -c "nvfp4 ring restore: identical" $O/kv_stream_parity.out)
nseg=$(grep -Ec "segments nvfp4: [0-9]+ windows.*; 0 failures" $O/kv_stream_parity.out); nun=$(grep -Ec "nvfp4 union: [0-9]+ rounds of 8 rows.*overflow 0, 0 failures" $O/kv_stream_parity.out)
echo "f6 policy headers $nf6 (want 3); nvfp4 ring restores $nrr, segment lines $nseg, union lines $nun (want 4 each: default + F1..F3)"
if [ "$nf6" != 3 ] || [ "$nrr" -lt 4 ] || [ "$nseg" -lt 4 ] || [ "$nun" -lt 4 ]; then echo fail > $O/kv_stream_parity.verdict; fi
echo "stream verdict: $(cat $O/kv_stream_parity.verdict)"
cp $O/kv_stream_parity.verdict $O/stream.verdict
probe() {  # NAME ENGINE EXTRA
  $SERVE_PY/bin/python3 /var/lib/foxfire/crown/base/jobs/spec_probe2.py --engine $2 --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $O/$1 \
    --modes spec0,dflash8 --kinds text,code,reasoning,json,tool --conc 1 --nreq 1 --extra="$3" > $O/$1.log 2>&1 || true
}
probe ctl $BASE_ENGINE ""
probe f0 $F6_ENGINE ""
probe f3 $F6_ENGINE "--kv-f6 kv"
$SERVE_PY/bin/python3 - "$O" "$BASE_ENGINE" "$F6_ENGINE" <<'PY' > $O/eq.verdict
import json, sys
o, base, new = sys.argv[1:4]
arms = {"ctl": (base, None), "f0": (new, None), "f3": (new, "--kv-f6")}
bad, p = [], {}
for n, (eng, flag) in arms.items():
    try:
        p[n] = json.load(open(f"{o}/{n}/probe.json"))
    except Exception as ex:
        bad.append(f"{n}: no probe.json ({ex!r})"); continue
    if p[n].get("engine") != eng: bad.append(f"{n}: probe ran {p[n].get('engine')}, wanted {eng}")
    for mode in ("spec0", "dflash8"):
        m = p[n]["modes"].get(mode)
        if not m or not m.get("loaded"): bad.append(f"{n} {mode} not loaded"); continue
        if not any(eng in c for c in m["cmd"]): bad.append(f"{n} {mode}: recorded command does not run {eng}")
        has = any(flag in c for c in m["cmd"]) if flag else not any("--kv-f6" in c for c in m["cmd"])
        if not has: bad.append(f"{n} {mode}: recorded command {'lacks' if flag else 'carries'} the --kv-f6 flag")
def hashes(n):
    out = {}
    for mode in ("spec0", "dflash8"):
        for kind in ("text", "code", "reasoning", "json", "tool"):
            try:
                e = p[n]["modes"][mode]["equivalence"][kind]
            except Exception:
                bad.append(f"{n} {mode} {kind}: missing"); continue
            if "error" in e or not e.get("sha"): bad.append(f"{n} {mode} {kind}: error")
            else: out[(mode, kind)] = e["sha"]
    return out
h = {n: hashes(n) for n in p}
if "f0" in h and "ctl" in h:
    if len(h["f0"]) != 10 or len(h["ctl"]) != 10: bad.append(f"f0 vs ctl: fewer than 10 hashes ({len(h['f0'])}, {len(h['ctl'])})")
    for k in h["f0"]:
        if h["ctl"].get(k) != h["f0"][k]: bad.append(f"f0 vs ctl: {k} differs")
if "f3" in h and len(h["f3"]) != 10: bad.append(f"f3: fewer than 10 hashes ({len(h['f3'])})")
if "f3" in h and "f0" in h:
    print("f3 differs from f0 in", sum(h["f3"].get(k) != h["f0"].get(k) for k in h["f0"]), "of", len(h["f0"]), "hashes (reported, not graded)", file=sys.stderr)
print(json.dumps({n: {"%s/%s" % k: v[:12] for k, v in hh.items()} for n, hh in h.items()}, indent=1), file=open(f"{o}/hashes.json", "w"))
for x in bad: print("grader:", x, file=sys.stderr)
print("fail" if bad else "pass")
PY
echo "eq verdict: $(cat $O/eq.verdict)"
# BASIN resident-vs-tiered identity under F3, by the engine's own lines: every server of the matrix runs with the policy in its environment
export BASALT_QWEN4_KV_F6=kv
$SERVE_PY/bin/python3 /var/lib/foxfire/crown/mem/jobs/basin_matrix.py --engine $F6_ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --mode native \
  --cases i01_identity_1x64k,i02_identity_4x256k --pool-mib 16384 --out $O/basin > $O/basin.out 2>&1
echo "basin_matrix exit $?"; grep -E "^CASE|^VERDICT" $O/basin.out
unset BASALT_QWEN4_KV_F6
nlog=$(grep -rl "kv-f6: NVFP4 writer policy kv (K F6, V F6)" $O/basin 2>/dev/null | wc -l)
echo "server logs that carry the engine's own policy line: $nlog"
$SERVE_PY/bin/python3 - $O/basin/matrix.json $nlog > $O/basin.verdict <<'PY'
import json, sys
d = json.load(open(sys.argv[1])); st = [c["status"] for c in d["cases"].values()]
ok = len(st) >= 2 and all(s == "pass" for s in st) and d.get("verdict") == "pass" and int(sys.argv[2]) >= 2
print("pass" if ok else "fail")
PY
echo "basin verdict: $(cat $O/basin.verdict)"
all=pass; for p in f6_parity nvfp4_same stream eq basin; do [ "$(cat $O/$p.verdict 2>/dev/null)" = pass ] || all=fail; done
echo $all > $O/job.verdict
cp $O/*.verdict $GPUQ_JOB_DIR/ 2>/dev/null
echo $all > $GPUQ_JOB_DIR/verdict
echo "job verdict: $all"
exit 0
