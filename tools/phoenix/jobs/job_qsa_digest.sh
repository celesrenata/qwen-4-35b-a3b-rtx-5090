# PHOENIX C2 H-tie test (QSA_PARTITION_ANALYSIS.md amendment 2): frozen fixture, arms 16384 and 4096, engine basalt-phx-qsadbg with the
# score digest, native. Verdict = harness pass and both digests written.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1
T=/var/lib/foxfire/phoenix/tools; SP=/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env
O=/var/lib/foxfire/phoenix/qsa/digest-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
ge=$(sha256sum $ENG/bin/basalt | cut -d" " -f1); echo "engine $ENG $ge" | tee $O/hash.txt
[ "$ge" = "$ESHA" ] || { echo hash mismatch; exit 2; }
$SP/bin/python3 $T/qsa_partition_fixture.py run --fixture /var/lib/foxfire/phoenix/qsa/fixture-B0.json --engine $ENG --serve-py $SP --pack $KVP --out $O/run \
  --chunks 16384,4096 --no-dump --digest > $O/run.out 2>&1
grep -E "^(CMP|VERDICT)" $O/run.out | cut -c1-300
python3 $T/qsa_digest_compare.py $O/run/chunk-16384/digest.txt $O/run/chunk-4096/digest.txt > $O/compare.json; head -c 3000 $O/compare.json
grep -qx "VERDICT pass" $O/run.out && [ -s $O/run/chunk-16384/digest.txt ] && [ -s $O/run/chunk-4096/digest.txt ] && echo pass > $GPUQ_JOB_DIR/verdict
exit 0
