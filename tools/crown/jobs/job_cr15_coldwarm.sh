# CR-15 priority 0 diagnostic (RELEASE_CLOSEOUT_DIRECTIVE.md addendum): tools/crown/cr15_coldwarm_probe.py on ENGSEL (F incumbent | R rc2), speculation off,
# R0M-KV pack, CR-14 prefix workload seed 1 scale 1.0 long-tokens 135000 (the bench's), --prefill 16384 (the bench's). Hash-gated. Verdict = the probe's.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1
case $ENGSEL in
  F) ENG=/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2; ESHA=9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5;;
  R) ENG=/nix/store/x0rs6pki3cf8ysrdq3pw4y7xx4izwbvb-basalt-qwen4-crown-rc2-0.7.2; ESHA=549178402b3502e8d4b14c89157b93f59b97e69d930aad5a5883dc3ce88504ec;;
  *) exit 2;;
esac
SP=/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env
O=/var/lib/foxfire/crown/cr15/coldwarm-$ENGSEL-${SPECM:-native}-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
got=$(sha256sum $ENG/bin/basalt | cut -d" " -f1); gp=$(sha256sum $KVP | cut -d" " -f1)
echo "engine $ENG sha256 $got; pack $KVP sha256 $gp" | tee $O/hash.txt
[ "$got" = "$ESHA" ] && [ "$gp" = "$KV_SHA256" ] || { echo hash mismatch; exit 2; }
$SP/bin/python3 /var/lib/foxfire/crown/cr15/jobs/cr15_coldwarm_probe.py --engine $ENG --serve-py $SP --pack $KVP --out $O --tree /var/lib/foxfire/crown/mem/jobs/basalt-tree \
  --seed 1 --scale 1.0 --long-tokens 135000 --ctx 149504 --prefill 16384 --spec ${SPECM:-native} > $O/probe.out 2>&1
tail -60 $O/probe.out
grep -qx "VERDICT pass" $O/probe.out && echo pass > $GPUQ_JOB_DIR/verdict
du -sh $O; rm -f $O/*/qsa.bin.keep
exit 0
