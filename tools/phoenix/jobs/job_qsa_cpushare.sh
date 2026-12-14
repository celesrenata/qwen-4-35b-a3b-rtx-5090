# PHOENIX C amendment 3 (H-cpu): fixture arms 16384, 4096 on rc2 native with --prefill-cpu-share 0. Verdict = harness pass.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1
T=/var/lib/foxfire/phoenix/tools; SP=/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env
ENG=/nix/store/x0rs6pki3cf8ysrdq3pw4y7xx4izwbvb-basalt-qwen4-crown-rc2-0.7.2
O=/var/lib/foxfire/phoenix/qsa/cpushare-$(basename $GPUQ_JOB_DIR); mkdir -p $O; echo fail > $GPUQ_JOB_DIR/verdict
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = 549178402b3502e8d4b14c89157b93f59b97e69d930aad5a5883dc3ce88504ec ] || exit 2
$SP/bin/python3 $T/qsa_partition_fixture.py run --fixture /var/lib/foxfire/phoenix/qsa/fixture-B0.json --engine $ENG --serve-py $SP --pack $KVP --out $O/run \
  --chunks 16384,4096 --no-dump --extra "--prefill-cpu-share 0" > $O/run.out 2>&1
grep -E "^(ARM|CMP|VERDICT)" $O/run.out | cut -c1-260
for c in 16384 4096; do grep -h "pinned cache complement\|cpu-share\|CPU experts" $O/run/chunk-$c/server.out $O/run/chunk-$c/home/.cache/basalt/*/engine.log 2>/dev/null | head -3 | cut -c1-200; done
grep -qx "VERDICT pass" $O/run.out && echo pass > $GPUQ_JOB_DIR/verdict
exit 0
