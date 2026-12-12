. /var/lib/foxfire/nw01/scripts/env_nw01.sh
chk() { [ "$(sha256sum $1/bin/basalt | cut -d" " -f1)" = $2 ] || { echo "hash $1" >&2; exit 2; }; }
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
CR=/var/lib/foxfire/crown/idx
T=$CR/tools
PY312=/nix/store/4dr4iyc0j48m4f899afvjrdg39fld7sp-python3-3.12.16-env/bin/python3
# the probes start their servers in new sessions; on any exit or stop of this job, kill every process that carries this job's GPUQ_JOB
reap() { for f in /proc/[0-9]*/environ; do p=${f#/proc/}; p=${p%/environ}; [ "$p" = $$ ] && continue
  tr '\0' '\n' < $f 2>/dev/null | grep -qx "GPUQ_JOB=$GPUQ_JOB" && kill -KILL $p 2>/dev/null; done; }
trap 'reap; exit 143' TERM INT
trap reap EXIT
# CROWN CR-03 Stage 0: the four named L6 tasks (needle-32-001,toolcall-128-017,toolcall-32-098,toolcall-32-030) traced on the crown-idx-dbg engine for arms fp32,e4m3,selective: one fresh server per (arm, task) with
# BASALT_QWEN4_QSA_TRACE (selections) and BASALT_QWEN4_QSA_SCORE_TRACE (the scorers' own block scores, dequantized whatever the key format) on.
# cr03_selmatch.py compare: per arm vs fp32 the selection overlap, near-cutoff flips, score error, and per layer the divergence ranking (the three layers of
# the selective-FP32 arm).  Verdict: pass when every planned run is complete and carries its arm's own banner tokens and the engine's trace magic
# (cr03_selmatch.py grade) and the comparison was written; the overlaps are the measurement.
export BASALT_QWEN4_PROMPT_WHOLE=1
DBG=/nix/store/i1f82n088chf586dgy7x4m284sscr2pb-basalt-qwen4-crown-idx-dbg-0.7.2
chk $DBG 002fe6018e749dc596095e974ab41c3078bcb36d9563834e0462c2d7a679ba42
B=$CR/stage0/cr03e-s0; rm -rf $B; mkdir -p $B
W=/root/integ/ink/work/work-qwen4.jsonl.gz
$PY312 $T/cr03_selmatch.py selftest > $B/selftest.txt 2>&1; st=$?
$SERVE_PY/bin/python3 $T/lv05_trace_run.py --engine $DBG --serve-py $SERVE_PY --pack $KVP --work $W --out $B/named --tasks needle-32-001,toolcall-128-017,toolcall-32-098,toolcall-32-030 --arm 'fp32=' --arm 'e4m3=--indexer-fp8' --arm 'selective=--indexer-repr e4m3 --indexer-fp32-layers 8,7,9' --repeat 2 --windows 64 > $B/named.log 2>&1 || true
TASKARGS=$(for t in $(echo needle-32-001,toolcall-128-017,toolcall-32-098,toolcall-32-030 | tr , ' '); do printf -- "--task %s " $t; done)
cmp=0
$PY312 $T/cr03_selmatch.py compare $B/named $TASKARGS --arms fp32,e4m3,selective --ref fp32 --rep 0 --rank-arm e4m3 --out $B/stage0_rep0.json >> $B/compare.txt 2>&1 || cmp=1
$PY312 $T/cr03_selmatch.py compare $B/named $TASKARGS --arms fp32,e4m3,selective --ref fp32 --rep 1 --rank-arm e4m3 --out $B/stage0_rep1.json >> $B/compare.txt 2>&1 || cmp=1
$PY312 $T/cr03_selmatch.py compare $B/named $TASKARGS --arms fp32 --ref fp32 --rep 1 --ref-rep 0 --out $B/floor_rep1.json >> $B/compare.txt 2>&1 || cmp=1
cp $B/stage0_rep0.json $B/stage0.json 2>/dev/null
V=$($PY312 $T/cr03_selmatch.py grade $B/named --arms fp32,e4m3,selective --tasks needle-32-001,toolcall-128-017,toolcall-32-098,toolcall-32-030 --reps 2 --fp32-layers 8,7,9 --out $B/grade.json 2>$B/grade.err)
cp $B/stage0*.json $B/floor*.json $B/grade.json $GPUQ_JOB_DIR/ 2>/dev/null
if [ $st = 0 ] && [ $cmp = 0 ] && [ -s $B/stage0.json ] && [ "$V" = pass ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
