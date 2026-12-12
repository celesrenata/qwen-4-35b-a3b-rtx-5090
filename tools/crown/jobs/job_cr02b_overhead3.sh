. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# CROWN CR-02B writer overhead (gpuq job on esnixi): the F6 KV writer policy against the legacy writer, engine basalt-crown-f6, pack R0-dense-q8, --kv nvfp4, one engine and one
# pack for every arm (only --kv-f6 differs).
#   (attempt 3 of this experiment: the two earlier attempts failed on harness defects, fixed in cr02b_overhead.py: per-boot nonce made greedy outputs differ between rounds, ncu unit 'ns'. R0-dense-q8 has no dflash2 section: the dense pack runs plain decode (spec0) and MTP depth 3 as its speculative verification
#   path, and DFlash2 depth 8 runs on the kaushikvira NVFP4 KV pack, which carries a dflash2 section; the writer path under verification is the same.)
#   e2e   tools/crown/cr02b_overhead.py: ~64K-token fresh prompt, prefill time (request to first content chunk) and decode tok/s at that context, spec0 (plain decode) and
#         dflash8 (DFlash2 depth 8: speculative verification), arms f0 (none) and f3 (kv, both sides: the policy's largest cost), 5 rounds, arms alternating, order reversed on odd rounds
#   ncu   the same script under Nsight Compute, kernels kv_append_q4 (prompt/prefill batch append) and kv_append_q4_step (decode and verification append), gpu__time_duration.sum
#         per launch, ~8K-token prompt, 1 round, f0 and f3; the throughput of this part is not used
# The verdict is `pass` when the harness checks of e2e hold (hashes, loaded, prompt size, the engine's own kv-f6 line present for f3 and absent for f0, equal output between rounds).
# The overhead numbers are the measurement; the 2 percent gate is applied in the report, not here.
E=/nix/store/1xg3bwjy43l9vzkjwas8skap2d5sway7-basalt-qwen4-crown-f6-0.7.2
[ "$(sha256sum $E/bin/basalt | cut -d" " -f1)" = 07e8e0246fd4b5781c9aa3a63c5cef788ef6e732081e983cfad14c05b8658c54 ] || { echo "engine hash" >&2; exit 2; }
P=/var/lib/foxfire/packs-candidates/crown-acc/R0-dense-q8.basalt
[ "$(sha256sum $P | cut -d" " -f1)" = def0a9161a3766cfaf92e0ccdc69d4c8b02c78b4438d3c3912bc11ddde0389c8 ] || { echo "pack hash" >&2; exit 2; }
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
unset BASALT_QWEN4_KV_F6
DENSE_MODES=${DENSE_MODES:-spec0,mtp3}
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt; KVP_MODES=${KVP_MODES-dflash8}
T=/var/lib/foxfire/crown/f6/jobs/cr02b_overhead.py
O=/var/lib/foxfire/crown/f6/overhead/$(basename $GPUQ_JOB_DIR); rm -rf $O; mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
sha256sum $T $E/bin/basalt $P > $O/hashes.sha256
$SERVE_PY/bin/python3 $T selftest > $O/selftest.txt 2>&1 || exit 1
$SERVE_PY/bin/python3 $T --arm f0=none --arm f3=kv --engine $E --serve-py $SERVE_PY --pack $P --prof $PROF --out $O/e2e --rounds 5 --modes $DENSE_MODES > $O/e2e.out 2> $O/e2e.err; tail -1 $O/e2e.out > $O/e2e.verdict
echo "e2e verdict: $(cat $O/e2e.verdict)"
if [ -n "$KVP_MODES" ]; then
  $SERVE_PY/bin/python3 $T --arm f0=none --arm f3=kv --engine $E --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $O/e2e-kvp --rounds 5 --modes $KVP_MODES > $O/e2e-kvp.out 2> $O/e2e-kvp.err; tail -1 $O/e2e-kvp.out > $O/e2e-kvp.verdict
  echo "e2e-kvp verdict: $(cat $O/e2e-kvp.verdict)"
fi
NCU=$(ls /nix/store/*-nsight_compute-*/bin/ncu 2>/dev/null | head -1)
if [ -n "$NCU" ]; then
  $SERVE_PY/bin/python3 $T --arm f0=none --arm f3=kv --engine $E --serve-py $SERVE_PY --pack $P --prof $PROF --out $O/ncu --rounds 1 --target-tokens 8000 --min-prompt 6000 --max-tokens 200 --modes $DENSE_MODES --ncu $NCU > $O/ncu.out 2> $O/ncu.err; tail -1 $O/ncu.out > $O/ncu.verdict
  if [ -n "$KVP_MODES" ]; then $SERVE_PY/bin/python3 $T --arm f0=none --arm f3=kv --engine $E --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $O/ncu-kvp --rounds 1 --target-tokens 8000 --min-prompt 6000 --max-tokens 200 --modes $KVP_MODES --ncu $NCU > $O/ncu-kvp.out 2> $O/ncu-kvp.err; tail -1 $O/ncu-kvp.out > $O/ncu-kvp.verdict; fi
else echo "no ncu" > $O/ncu.verdict; fi
echo "ncu verdict: $(cat $O/ncu.verdict)"
# the job verdict is pass only when every e2e part passed
v=pass; for f in $O/e2e.verdict $O/e2e-kvp.verdict; do [ -f $f ] && [ "$(cat $f)" != pass ] && v=fail; done
echo $v > $GPUQ_JOB_DIR/verdict
mkdir -p $GPUQ_JOB_DIR/out; for d in e2e e2e-kvp ncu ncu-kvp; do [ -f $O/$d/overhead.json ] && cp $O/$d/overhead.json $GPUQ_JOB_DIR/out/$d.json; done
cp $O/*.verdict $O/*.err $O/hashes.sha256 $GPUQ_JOB_DIR/out/ 2>/dev/null
exit 0
