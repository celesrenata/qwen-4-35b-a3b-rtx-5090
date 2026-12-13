# PHOENIX C1 QSA partition fixture (docs/phoenix/QSA_PARTITION_ANALYSIS.md). gpuq job on esnixi. Wrapper sets ENG, ESHA, TAG.
# Native arms over all chunk sizes, then DFlash2 arms 16384, 8193, 9753. R0M-KV pack, nvfp4 KV (hash-gated). Verdict = both harness runs pass.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1
T=/var/lib/foxfire/phoenix/tools; SP=/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env
O=/var/lib/foxfire/phoenix/qsa/$TAG-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
ge=$(sha256sum $ENG/bin/basalt | cut -d" " -f1); gp=$(sha256sum $KVP | cut -d" " -f1); gf=$(sha256sum /var/lib/foxfire/phoenix/qsa/fixture-B0.json | cut -d" " -f1)
echo "engine $ENG $ge; pack $gp; fixture $gf" | tee $O/hash.txt
[ "$ge" = "$ESHA" ] && [ "$gp" = "$KV_SHA256" ] && [ "$gf" = 5b063c284195199c94329915ea2a57ea758ee73c07af8d0a05ecee5df6d2b510 ] || { echo hash mismatch; exit 2; }
bash $T/telemetry.sh start $O
$SP/bin/python3 $T/qsa_partition_fixture.py run --fixture /var/lib/foxfire/phoenix/qsa/fixture-B0.json --engine $ENG --serve-py $SP --pack $KVP --out $O/native \
  --chunks 16384,8192,4096,2048,8193,4097,2050,9753 > $O/native.out 2>&1
$SP/bin/python3 $T/qsa_partition_fixture.py run --fixture /var/lib/foxfire/phoenix/qsa/fixture-B0.json --engine $ENG --serve-py $SP --pack $KVP --out $O/dflash --spec dflash \
  --chunks 16384,8193,9753 > $O/dflash.out 2>&1
bash $T/telemetry.sh stop $O > /dev/null
grep -hE "^(CMP|H_align|VERDICT)" $O/native.out $O/dflash.out | cut -c1-400
rm -f $O/*/chunk-*/qsa.bin.keep
grep -qx "VERDICT pass" $O/native.out && grep -qx "VERDICT pass" $O/dflash.out && echo pass > $GPUQ_JOB_DIR/verdict
du -sh $O
exit 0
