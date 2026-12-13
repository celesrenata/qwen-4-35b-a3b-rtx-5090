# CR-15 benchmark job (gpuq, esnixi), docs/crown/CR15_RC2_PROTOCOL.md. Copy of job_cr14_run.sh with ENGSEL R = basalt-crown-rc2 added and output under crown/cr15; tools still from crown/cr14. Wrapper sets KIND, ENGSEL (F|R), TAGN, SPEC, EXTRA, RUN, PREFILL, LONG.
# Both engines run the R0M-KV pack (sha gated) at --kv nvfp4 --greedy, --max-context 149504 --max-running 6 unless EXTRA says otherwise (the corpus and mtbench control line).
# stream: tools/crown/cr14_stream.py. prefix: cr14_prefix_bench.py --plain (history past 131,072 tokens, cache off vs on, forks, compaction). mt: tools/crown/mtbench/runner.py. corpus: inkbench_d.py (185 tasks).
# Verdict is the tool's own (result.json / bench.json / responses.jsonl count == 185); corpus validation is graded later on the Mac with t2_taskdiff.py.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
. /root/integ/tools/integrated/env.sh
export BASALT_QWEN4_PROMPT_WHOLE=1
case $ENGSEL in
  F) ENG=/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2; ESHA=9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5;;
  R) ENG=/nix/store/x0rs6pki3cf8ysrdq3pw4y7xx4izwbvb-basalt-qwen4-crown-rc2-0.7.2; ESHA=549178402b3502e8d4b14c89157b93f59b97e69d930aad5a5883dc3ce88504ec;;
  P) ENG=/nix/store/72y71sg11ygk16qv2pvbfx4h7fnz74dz-basalt-qwen4-crown-rc2-p1-0.7.2; ESHA=f31087cdf7681b39d059dbcd6a0e51d3961ee0e3e84db8cf4033977900028ae8;;
  *) echo "ENGSEL?" >&2; exit 2;;
esac
SP=/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env
C=/var/lib/foxfire/crown/cr14
O=/var/lib/foxfire/crown/cr15/runs/${KIND}-${ENGSEL}-${TAGN}${RUN:+-$RUN}/$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
got=$(sha256sum $ENG/bin/basalt | cut -d" " -f1); gp=$(sha256sum $KVP | cut -d" " -f1)
if [ "$got" != "$ESHA" ] || [ "$gp" != "$KV_SHA256" ]; then echo "hash mismatch: engine $got pack $gp" | tee $O/hash.txt; exit 2; fi
echo "engine $ENG sha256 $got; pack $KVP sha256 $gp; job $GPUQ_JOB_DIR; $KIND $ENGSEL $TAGN spec=$SPEC extra=$EXTRA" | tee $O/hash.txt
DRF=""; [ "${SPEC:-8}" != 0 ] && DRF="--drafter dflash2"
case $KIND in
  stream)
    $SP/bin/python3 $C/tools/cr14_stream.py --engine $ENG --expect-engine-sha $ESHA --pack $KVP --serve-py $SP --out $O --label $ENGSEL-$TAGN --spec ${SPEC:-8} --extra "${EXTRA:-}" > $O/run.out 2>&1
    tail -2 $O/run.out
    [ "$($SP/bin/python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("verdict"))' $O/result.json 2>/dev/null)" = pass ] && echo pass > $GPUQ_JOB_DIR/verdict;;
  prefix)
    if [ "${SPEC:-8}" = 0 ]; then MS=native; else MS=dflash; fi
    $SP/bin/python3 $C/tools/cr14_prefix_bench.py --plain --engine $ENG --serve-py $SP --pack $KVP --spec $MS --spec-depth ${SPEC:-8} --ctx 149504 --running 2 --prefill ${PREFILL:-16384} \
      --tree /var/lib/foxfire/crown/mem/jobs/basalt-tree --scale 1.0 --long-tokens ${LONG:-135000} --modes off,on_pool_off --out $O/run > $O/bench.out 2>&1
    grep -E "^MODE|^VERDICT|^\{" $O/bench.out
    [ "$($SP/bin/python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("verdict"))' $O/run/bench.json 2>/dev/null)" = pass ] && echo pass > $GPUQ_JOB_DIR/verdict;;
  mt)
    $SP/bin/python3 /var/lib/foxfire/crown/mtbench/tools/runner.py --engine $ENG --expect-engine-sha $ESHA --pack $KVP --serve-py $SP --out $O --seed 1212 --label cr14-$ENGSEL-$TAGN --port 18093 \
      --server-args "--max-context 149504 --max-running 6 $DRF --spec ${SPEC:-8} --kv nvfp4 --greedy --gpu 0 --vram-reserve-mib 1024 ${EXTRA:-}" > $O/runner.out 2>&1
    tail -3 $O/runner.out
    [ "$($SP/bin/python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("verdict"))' $O/result.json 2>/dev/null)" = pass ] && echo pass > $GPUQ_JOB_DIR/verdict;;
  corpus)
    cd /root/integ
    $PY /root/integ/tools/integrated/inkcmp/inkbench_d.py --arm $ENGSEL-$TAGN --out $O --work /root/integ/ink/work/work-qwen4.jsonl.gz --plan /root/integ/ink/work/plan.json --passes 6:full \
      --boot-engine $ENG --pack $KVP --spec ${SPEC:-8} --drafter dflash2 --server-extra "${EXTRA:-}" > $O/inkbench.out 2>&1
    sha256sum $KVP > $O/pack.sha256; echo $ENG > $O/engine.path; echo "$ESHA" > $O/engine.sha256
    l=$(wc -l < $O/L6-full/responses.jsonl 2>/dev/null || echo 0)
    # the engine's own server line must carry the arm's spec and max-running (evidence, not file names)
    ln=$(grep -h -m1 "drafter=\|ctx=.*kv=" $O/server.stdout 2>/dev/null | head -1); echo "$ln" > $O/arm.txt
    [ "$l" = 185 ] && { [ "${SPEC:-8}" = 0 ] || [[ "$ln" == *"spec=${SPEC:-8}"* ]]; } && [[ "$ln" == *"max-running=6"* || "$EXTRA" == *max-running* ]] && { [[ "$EXTRA" != *--prefill* ]] || [[ "$ln" == *"prefill=8192"* ]]; } && echo pass > $GPUQ_JOB_DIR/verdict;;
esac
nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader >> $O/vram_after.txt
echo "job verdict: $(cat $GPUQ_JOB_DIR/verdict)"
exit 0
