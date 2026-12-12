# CROWN CR-03 #2179 (butterfly indexer) evaluation (gpuq job on esnixi). Reads $HERE/cr03_2179.env: CR03_BASE_ENGINE/_SHA256 (basalt-crown-idx), CR03_NEW_ENGINE/_SHA256
# (basalt-crown-idx-2179), CR03_BASE_TESTS (basalt-crown-idx-2179t-tests: the new parity test with the unported kernel), CR03_NEW_TESTS (basalt-crown-idx-2179-tests).
# Parts (each writes $O/<part>.verdict; the job verdict is pass only when hash, parity and the two harness parts are pass; the performance gates are read from bench.json and
# ab.json, they are the experiment's result and not a job failure):
#   hash     engine sha256 gate
#   parity   qsa_scores_parity of the new tests exits 0 and prints its own width-invariance line "bitwise ... ok", "qsa_scores_parity: OK", and no FAIL/DIFFERS line;
#            the base tests binary runs the same program against the unported kernel (control: its width-invariance line must also read bitwise)
#   bench    two alternating runs of each binary (100 iters), cr03_2179_bench.py gate on the `bench scores` lines
#   ab       cr03_decode_ab.py: native (spec0) and DFlash2 depth 8 decode tok/s at ~128K context, 3 rounds, base vs 2179
HERE=${CR03_HERE:-/var/lib/foxfire/crown/idx/jobs}
. $HERE/cr03_2179.env
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
STEPS=${CR03_STEPS:-hash,parity,bench,ab}
O=/var/lib/foxfire/crown/idx/run-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
has() { [[ ,$STEPS, == *,$1,* ]]; }
gb=$(sha256sum $CR03_BASE_ENGINE/bin/basalt | cut -d" " -f1); gn=$(sha256sum $CR03_NEW_ENGINE/bin/basalt | cut -d" " -f1)
if [ "$gb" != "$CR03_BASE_ENGINE_SHA256" ] || [ "$gn" != "$CR03_NEW_ENGINE_SHA256" ]; then echo "engine hash mismatch: base $gb new $gn" | tee $O/hash.txt; exit 2; fi
echo "base $CR03_BASE_ENGINE sha256 $gb; new $CR03_NEW_ENGINE sha256 $gn" | tee $O/hash.txt
for t in $CR03_BASE_TESTS $CR03_NEW_TESTS; do echo "qsa_scores_parity $t sha256 $(sha256sum $t/bin/qsa_scores_parity | cut -d' ' -f1)" | tee -a $O/hash.txt; done
echo pass > $O/hash.verdict
WI='^width invariance, windows 1..8, strides ID and 10 ID, 65K/129K/223K cells: [0-9]+ score comparisons bitwise; selection from them vs the reference scores ([0-9]+) / \1 identical  ok$'
if has parity; then
  ok=1
  for k in new base; do
    t=$CR03_NEW_TESTS; [ $k = base ] && t=$CR03_BASE_TESTS
    timeout 3600 $t/bin/qsa_scores_parity 100 > $O/parity_$k.out 2>&1; rc=$?; echo $rc > $O/parity_$k.rc
    echo "parity $k exit $rc"; grep -E "width invariance|qsa_scores_parity:" $O/parity_$k.out
    [ $rc = 0 ] || ok=0
    grep -Eq "FAIL|DIFFERS" $O/parity_$k.out && { ok=0; echo "parity $k: a FAIL/DIFFERS line"; }
    grep -Eq "$WI" $O/parity_$k.out || { ok=0; echo "parity $k: missing width-invariance line"; }
    grep -q "^qsa_scores_parity: OK" $O/parity_$k.out || { ok=0; echo "parity $k: missing final OK"; }
    # the program's other results are read too: the per-case bitwise lines of every coded format must still be present
    [ "$(grep -c 'entry runs bitwise.* ok$' $O/parity_$k.out)" -ge 9 ] || { ok=0; echo "parity $k: fewer than 9 coded-format lines"; }
  done
  [ $ok = 1 ] && echo pass > $O/parity.verdict || echo fail > $O/parity.verdict
  echo "parity verdict: $(cat $O/parity.verdict)"
fi
if has bench; then
  fl=""
  for r in 1 2; do for k in base new; do
    t=$CR03_NEW_TESTS; [ $k = base ] && t=$CR03_BASE_TESTS
    timeout 3600 $t/bin/qsa_scores_parity 100 > $O/bench_$k$r.out 2>&1; fl="$fl $O/bench_$k$r.out"
  done; done
  $SERVE_PY/bin/python3 /var/lib/foxfire/crown/idx/tools/cr03_2179_bench.py $fl > $O/bench.txt 2> $O/bench.err; tail -1 $O/bench.txt > $O/bench.json
  cat $O/bench.txt | awk '$1==132096 || $1==228352' | head -80; tail -1 $O/bench.txt
  if grep -q '"harness_ok": true' $O/bench.json; then echo pass > $O/bench.verdict; else echo fail > $O/bench.verdict; fi
  echo "bench verdict: $(cat $O/bench.verdict) (gate in bench.json)"
fi
if has ab; then
  $SERVE_PY/bin/python3 /var/lib/foxfire/crown/idx/tools/cr03_decode_ab.py --arm base=$CR03_BASE_ENGINE --arm n2179=$CR03_NEW_ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF \
    --out $O/ab --rounds 3 --modes spec0,dflash8 > $O/ab.out 2> $O/ab.err
  tail -5 $O/ab.err; cat $O/ab.out | tail -30
  [ "$(tail -1 $O/ab.out)" = pass ] && echo pass > $O/ab.verdict || echo fail > $O/ab.verdict
  echo "ab verdict: $(cat $O/ab.verdict)"
fi
all=pass
for p in hash parity bench ab; do has $p && { [ "$(cat $O/$p.verdict 2>/dev/null)" = pass ] || all=fail; }; done
echo $all > $O/job.verdict
cp $O/*.verdict $O/bench.json $O/ab/ab.json $GPUQ_JOB_DIR/ 2>/dev/null
echo $all > $GPUQ_JOB_DIR/verdict
exit 0
