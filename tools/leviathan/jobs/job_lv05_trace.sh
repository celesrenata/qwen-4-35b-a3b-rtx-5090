. /var/lib/foxfire/nw01/scripts/env_nw01.sh
chk() { [ "$(sha256sum $1/bin/basalt | cut -d" " -f1)" = $2 ] || { echo "hash $1" >&2; exit 2; }; }
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
L=/var/lib/foxfire/leviathan/lv05
PY312=/nix/store/4dr4iyc0j48m4f899afvjrdg39fld7sp-python3-3.12.16-env/bin/python3
# LV-05 targeted trace: the four named L6 tasks (needle-32-001,toolcall-128-017,toolcall-32-098,toolcall-32-030) under FP32 and FP8 (two repetitions each, FP32 stability) on the lv05dbg engine with the
# QSA selection trace and the block-score trace on; then the rounding-only engine (lv05dbgrnd: FP32 storage, E4M3-rounded values) against FP8 on the lost and
# gained tasks.  Verdict: pass when every planned run is complete and carries the engine's own banner and trace magic (lv05_trace_grade.py); the outputs
# and the selection comparison are the measurement.
DBG=/nix/store/6djqwzbgrdmw7xi3591g3kxyxxhmv5ad-basalt-qwen4-lv05-dbg-0.7.2
RND=/nix/store/ryyaa3ybx2c4cz03bqfmsxjd5fqkn52p-basalt-qwen4-lv05-dbgrnd-0.7.2
chk $DBG 322fefb496c73fe88cde1b6a5c84ae8ca8c579624af498517e002f6db97666d9
chk $RND da9b93f42bca84c127fea6942d45e80d055f0b6c6c3a4be71d536291c3275ea3
B=$L/trace; rm -rf $B; mkdir -p $B
W=/root/integ/ink/work/work-qwen4.jsonl.gz
R=$L/tools/lv05_trace_run.py
$SERVE_PY/bin/python3 $R --engine $DBG --serve-py $SERVE_PY --pack $KVP --work $W --out $B/named --tasks needle-32-001,toolcall-128-017,toolcall-32-098,toolcall-32-030 --arm fp32= --arm fp8=--indexer-fp8 --repeat 2 > $B/named.log 2>&1 || true
for T in $(echo needle-32-001,toolcall-128-017,toolcall-32-098,toolcall-32-030 | tr , ' '); do
  $PY312 $L/tools/lv05_selmatch.py $B/named --task $T --out $B/selmatch-$T.json >> $B/selmatch.log 2>&1 || true
done
ALL=codeedit-32-004,needle-32-001,toolcall-128-017,toolcall-32-030,toolcall-32-056,toolcall-32-066,toolcall-32-072,toolcall-32-073,toolcall-32-098,toolcall-32-123,toolcall-32-005,toolcall-32-042,toolcall-32-046,toolcall-32-059,toolcall-32-062,toolcall-32-081,toolcall-32-089,toolcall-32-106
$SERVE_PY/bin/python3 $R --engine $DBG --serve-py $SERVE_PY --pack $KVP --work $W --out $B/dbg18 --tasks $ALL --arm fp32= --arm fp8=--indexer-fp8 --windows 64 > $B/dbg18.log 2>&1 || true
$SERVE_PY/bin/python3 $R --engine $RND --serve-py $SERVE_PY --pack $KVP --work $W --out $B/rnd18 --tasks $ALL --arm rnd= --windows 64 > $B/rnd18.log 2>&1 || true
V=$($SERVE_PY/bin/python3 $L/tools/lv05_trace_grade.py $B/named --plan fp32:needle-32-001,toolcall-128-017,toolcall-32-098,toolcall-32-030:2:1 --plan fp8:needle-32-001,toolcall-128-017,toolcall-32-098,toolcall-32-030:2:1 --out $B/grade-named.json 2>$B/grade.err)
V2=$($SERVE_PY/bin/python3 $L/tools/lv05_trace_grade.py $B/dbg18 --plan fp32:$ALL:1:1 --plan fp8:$ALL:1:1 --out $B/grade-dbg18.json 2>>$B/grade.err)
V3=$($SERVE_PY/bin/python3 $L/tools/lv05_trace_grade.py $B/rnd18 --plan rnd:$ALL:1:1 --out $B/grade-rnd18.json 2>>$B/grade.err)
echo "$V $V2 $V3" > $B/verdicts.txt
if [ "$V" = pass ] && [ "$V2" = pass ] && [ "$V3" = pass ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
