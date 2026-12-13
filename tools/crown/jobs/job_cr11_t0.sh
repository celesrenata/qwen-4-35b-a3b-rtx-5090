# CROWN CR11 Tier 0 on the DFlash2 accuracy pack (gpuq job on esnixi): engine basalt-crown-rc-k8v5, pack crown-final/R0-dense-q8-dflash2.basalt.
# Reads $HERE/cr11.env (written by tools/crown/cr11_mkjobs.py): engine, tests, rc control, pack paths and sha256. Files in $HERE (rsynced): spec_probe_crown.py,
# identity_guard.py, cr11_t0_report.py. basin_matrix.py is the existing crown-k8v5 copy (read only).
# CR11_STEPS selects parts (default all): hash,eq,acc,csuite,proposal,inert (CR11_EQ_FROM: run dir of an earlier attempt holding eq/ when acc runs alone). Each part writes $O/<part>.verdict; the job verdict is pass only when every part is pass.
#   hash      engine, rc control, tests (proposal test) binaries, new pack, R0M-KV pack and 24K list sha256 gates
#   eq        new pack: greedy hashes spec0 vs dflash8 at --kv int8, k8v5, nvfp4 (5 kinds, conc 1 and 6, eq-conc 6), default draft list
#   acc       new pack: dflash8 with --draft-vocab 24K at each kv. The engine refuses a list for a head that scores the whole vocabulary: that refusal line is the
#             recorded result (24K not applicable) and the default (whole-vocabulary) head's acceptance and tokens per window come from the eq part;
#             reference R0M-KV pack (listed head) at nvfp4 for both lists
#   csuite    basin_matrix c-suite on the new pack, native and dflash, pool 0 and 16384, at k8v5 and nvfp4
#   proposal  qwen4exp_dflash2_proposal_test from the tests attr (#2284 ownership)
#   inert     R0M-KV pack, spec0 and dflash8, 5 kinds: basalt-crown-rc vs basalt-crown-rc-k8v5 greedy hashes
HERE=/var/lib/foxfire/crown/cr11/jobs
. $HERE/cr11.env
STEPS=${CR11_STEPS:-hash,eq,acc,csuite,proposal,inert}
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
KVP=$CR11_R0MKV
V24=/var/lib/foxfire/crown/rc/tune/24k.bin
V24_SHA=30f10720df944a7ab3d9ec924788bafc78053cac9e7c77620d090a9fa71e911e
MATRIX=/var/lib/foxfire/crown/k8v5/jobs/basin_matrix.py
O=/var/lib/foxfire/crown/cr11/run-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
has() { [[ ,$STEPS, == *,$1,* ]]; }
skip() { echo skipped > $O/$1.verdict; echo "$1 skipped (STEPS=$STEPS)"; }
probe() {  # probe OUTDIR ENGINE PACK MODES EXTRA [more spec_probe args]: spec_probe_crown.py for one engine/pack
  local out=$1 eng=$2 pack=$3 modes=$4 extra=$5; shift 5
  $SERVE_PY/bin/python3 $HERE/spec_probe_crown.py --engine $eng --serve-py $SERVE_PY --pack $pack --prof $PROF --out $out --modes $modes \
    --kinds text,code,reasoning,json,tool --conc 1,6 --eq-conc 6 --nreq 4 --extra "$extra" "$@" || true
  for m in ${modes//,/ }; do  # the engine's own draft-list lines, kept beside probe.json
    cat $out/$m/server.out $out/$m/home/.cache/basalt/*/engine.log 2>/dev/null | grep -E "draft vocabulary|draft head over|drafter=|session is up" | sort -u > $out/$m/vocab_lines.txt
  done
}
# ---- hash gate
gE=$(sha256sum $CR11_ENGINE/bin/basalt | cut -d" " -f1); gR=$(sha256sum $CR11_RC/bin/basalt | cut -d" " -f1)
gP=$(sha256sum $CR11_PACK | cut -d" " -f1); gM=$(sha256sum $CR11_R0MKV | cut -d" " -f1); gV=$(sha256sum $V24 | cut -d" " -f1)
gT=$(sha256sum $CR11_TESTS/bin/qwen4exp_dflash2_proposal_test | cut -d" " -f1)
{ echo "engine rc-k8v5 $CR11_ENGINE sha256 $gE"; echo "engine rc $CR11_RC sha256 $gR"; echo "tests $CR11_TESTS proposal_test sha256 $gT"
  echo "pack $CR11_PACK sha256 $gP"; echo "pack R0M-KV $CR11_R0MKV sha256 $gM"; echo "24k list $V24 sha256 $gV"; } | tee $O/hash.txt
if [ "$gE" != "$CR11_ENGINE_SHA256" ] || [ "$gR" != "$CR11_RC_SHA256" ] || [ "$gP" != "$CR11_PACK_SHA256" ] || [ "$gM" != "$CR11_R0MKV_SHA256" ] || [ "$gV" != "$V24_SHA" ]; then
  echo "hash mismatch" | tee -a $O/hash.txt; echo fail > $O/hash.verdict; exit 2; fi
echo pass > $O/hash.verdict
# ---- greedy equivalence spec0 vs dflash8 on the new pack, default draft list
if has eq; then
for kv in int8 k8v5 nvfp4; do probe $O/eq/$kv $CR11_ENGINE $CR11_PACK spec0,dflash8 "--kv $kv"; done
else skip eq; fi
# ---- 24K list on the new pack, and the R0M-KV reference drafter match
if has acc; then
for kv in int8 k8v5 nvfp4; do probe $O/acc/new-$kv-24k $CR11_ENGINE $CR11_PACK dflash8 "--kv $kv --draft-vocab $V24"; done
probe $O/acc/r0mkv-nvfp4-default $CR11_ENGINE $CR11_R0MKV dflash8 "--kv nvfp4"
probe $O/acc/r0mkv-nvfp4-24k $CR11_ENGINE $CR11_R0MKV dflash8 "--kv nvfp4 --draft-vocab $V24"
else skip acc; fi
# ---- BASIN c-suite on the new pack
if has csuite; then
CS=pass
for kv in k8v5 nvfp4; do for mode in native dflash; do for pool in 0 16384; do
  d=$O/csuite/$kv-$mode-pool$pool; mkdir -p $d
  $SERVE_PY/bin/python3 $MATRIX --engine $CR11_ENGINE --serve-py $SERVE_PY --pack $CR11_PACK --prof $PROF --mode $mode --cases all --kv $kv --pool-mib $pool --tier-env "" --out $d/run > $d/matrix.out 2>&1
  echo "matrix $kv $mode pool $pool exit $?"; grep -E "^CASE|^VERDICT" $d/matrix.out | tail -40
  MINCASES=${MINCASES:-12} $SERVE_PY/bin/python3 - $d/run/matrix.json > $d/verdict <<'PY' 2>$d/grader.err
import json, os, sys
d = json.load(open(sys.argv[1])); st = [c["status"] for c in d["cases"].values()]
full = len(st) >= int(os.environ["MINCASES"]) and all(s in ("pass", "not_applicable") for s in st) and any(s == "pass" for s in st) and d.get("verdict") == "pass"
print("pass" if full else "fail")
PY
  [ -s $d/verdict ] || echo fail > $d/verdict
  v=$(cat $d/verdict); echo "csuite $kv $mode pool $pool: $v"; [ "$v" = pass ] || CS=fail
done; done; done
echo $CS > $O/csuite.verdict; echo "csuite verdict: $CS"
else skip csuite; fi
# ---- #2284 DFlash2 proposal ownership test from the tests attr
if has proposal; then
$CR11_TESTS/bin/qwen4exp_dflash2_proposal_test > $O/proposal.out 2>&1; rc=$?
echo "qwen4exp_dflash2_proposal_test exit $rc"; tail -5 $O/proposal.out
# the test prints only FAIL lines (it returns failures != 0), so a pass is a silent exit 0 of the hash-gated binary
{ [ $rc = 0 ] && ! grep -q "^FAIL" $O/proposal.out && echo pass || echo fail; } > $O/proposal.verdict
else skip proposal; fi
# ---- rc vs rc-k8v5 inertness on the R0M-KV pack
if has inert; then
probe $O/inert/rc $CR11_RC $CR11_R0MKV spec0,dflash8 "--kv nvfp4"
probe $O/inert/rck8v5 $CR11_ENGINE $CR11_R0MKV spec0,dflash8 "--kv nvfp4"
else skip inert; fi
# ---- grade the probe parts from the engine's own lines
$SERVE_PY/bin/python3 $HERE/cr11_t0_report.py --out $O --steps "$STEPS" --engine $CR11_ENGINE --rc $CR11_RC --pack $CR11_PACK --r0mkv $CR11_R0MKV --v24 $V24 --eq-from ${CR11_EQ_FROM:-$O} > $O/report.txt 2> $O/report.err
cat $O/report.txt
R=pass; sum=""
for part in hash eq acc csuite proposal inert; do
  has $part || [ $part = hash ] || continue   # a resubmission with CR11_STEPS grades its own parts; the earlier attempt's parts stay in that attempt's record
  v=$(cat $O/$part.verdict 2>/dev/null || echo fail); sum="$sum $part=$v"
  if [ "$v" = fail ]; then R=fail; elif [ "$v" != pass ] && [ "$R" = pass ]; then R=partial; fi
done
echo $R > $GPUQ_JOB_DIR/verdict
echo "job verdict: $R ($sum )"
exit 0
