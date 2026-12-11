# CROWN CR-03 lifecycle and parity tests (gpuq job on esnixi). Reads $HERE/cr03.env (CR03_ENGINE, CR03_TESTS: store paths of the
# basalt-crown-idx / basalt-crown-idx-tests outputs; CR03_ENGINE_SHA256: sha256 of $CR03_ENGINE/bin/basalt) from the files rsynced to $HERE.
# Runs the GPU programs of the -tests attr (built there, never run by the build): each must exit 0 AND print its own result lines
#   qsa_scores_parity       every coded key format at every score entry point bitwise vs the FP32 kernels over the decoded keys
#   qsa_key_format_parity   every writer's bytes (codes and scales) vs the host reference encoder, rollback, grouped commit, fused kernel
#   conversation_snapshot_test   A/B/A, cross-format rejection, partial rewrite, grouped stride, device copy
#   prompt_split_state_test      every format through the real session carve (resident, streamed, elastic-grouped)
#   kv_stream_parity / kv_nvfp4_parity   the BASIN parity programs, unchanged by this work
# Each part writes $O/<part>.verdict from the program's exit status AND its output lines (a grader that cannot fail is worse than none);
# the job verdict is pass only when every part is pass.
HERE=${CR03_HERE:-/var/lib/foxfire/crown/idx/jobs}
. $HERE/cr03.env
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
O=/var/lib/foxfire/crown/idx/run-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
got=$(sha256sum $CR03_ENGINE/bin/basalt | cut -d" " -f1)
if [ "$got" != "$CR03_ENGINE_SHA256" ]; then echo "engine hash mismatch: $got != $CR03_ENGINE_SHA256" | tee $O/hash.txt; exit 2; fi
echo "engine $CR03_ENGINE sha256 $got" | tee $O/hash.txt
for t in qsa_scores_parity qsa_key_format_parity conversation_snapshot_test prompt_split_state_test kv_stream_parity kv_nvfp4_parity; do
  echo "test binary $t sha256 $(sha256sum $CR03_TESTS/bin/$t | cut -d' ' -f1)" | tee -a $O/hash.txt
done
FMTS="e4m3 e4m3r e4m3g2 e4m3g4 e4m3g8 i8r i8g4 f16 bf16"
run() { name=$1; shift; echo "== $name"; timeout 5400 "$@" > $O/$name.out 2>&1; echo $? > $O/$name.rc; echo "$name exit $(cat $O/$name.rc)"; tail -4 $O/$name.out; }
# grade NAME REGEX... : exit 0, no FAIL/DIFFERS line, every REGEX present in the output
grade() {
  name=$1; shift
  rc=$(cat $O/$name.rc); ok=1
  [ "$rc" = 0 ] || ok=0
  bad="FAIL|DIFFERS"; [ -n "$LOOSE" ] && bad="DIFFERS"   # the BASIN programs print "0 failures" lines of their own: DIFFERS only
  if grep -Eq "$bad" $O/$name.out; then ok=0; echo "$name: a $bad line"; grep -E "$bad" $O/$name.out | head -5; fi
  for re in "$@"; do grep -Eq "$re" $O/$name.out || { ok=0; echo "$name: missing line /$re/"; }; done
  if [ $ok = 1 ]; then echo pass > $O/$name.verdict; else echo fail > $O/$name.verdict; fi
  echo "$name verdict: $(cat $O/$name.verdict)"
}
run qsa_scores_parity $CR03_TESTS/bin/qsa_scores_parity 20
re=(); for f in $FMTS; do re+=("^key format $f +[0-9]+ B/row .*entry runs bitwise.* ok$"); done
grade qsa_scores_parity "qsa_scores_parity: OK" "${re[@]}"
run qsa_key_format_parity $CR03_TESTS/bin/qsa_key_format_parity
re=(); for f in $FMTS; do re+=("^format $f: [0-9]+ B/row"); re+=("^  $f +fused decode kernel: row bytes == host encoder.* ok$"); re+=("^  $f +single append: row bytes == host encoder.* ok$"); re+=("^  $f +batched append: row bytes == host encoder.* ok$"); re+=("^  $f +rollback: .* ok$"); re+=("^  $f +spare-row recode \+ adversarial keys.* ok$"); re+=("^  $f +layer commit, interleaved rows, middle layer FP32.* ok$"); done
grade qsa_key_format_parity "qsa_key_format_parity: OK" "${re[@]}"
run conversation_snapshot_test $CR03_TESTS/bin/conversation_snapshot_test
grade conversation_snapshot_test "^conversation_snapshot_test: [0-9]+ checks passed"
run prompt_split_state_test $CR03_TESTS/bin/prompt_split_state_test
re=(); for f in $FMTS; do re+=("^prompt_split_state_test: indexer-repr $f, [0-9]+ B per pooled row"); done
grade prompt_split_state_test "^prompt_split_state_test: ok" "${re[@]}"
run kv_stream_parity $CR03_TESTS/bin/kv_stream_parity
LOOSE=1 grade kv_stream_parity "PASS$" "nvfp4 ring restore: identical" "segments nvfp4: [0-9]+ windows.*; 0 failures"
run kv_nvfp4_parity $CR03_TESTS/bin/kv_nvfp4_parity
LOOSE=1 grade kv_nvfp4_parity
all=pass; for p in qsa_scores_parity qsa_key_format_parity conversation_snapshot_test prompt_split_state_test kv_stream_parity kv_nvfp4_parity; do [ "$(cat $O/$p.verdict)" = pass ] || all=fail; done
echo $all > $O/job.verdict
cp $O/*.verdict $O/*.rc $GPUQ_JOB_DIR/ 2>/dev/null
echo $all > $GPUQ_JOB_DIR/verdict
exit 0
