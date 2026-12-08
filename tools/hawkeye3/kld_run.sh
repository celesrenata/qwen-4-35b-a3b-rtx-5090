#!/usr/bin/env bash
# kld_run.sh ARM CASE...   teacher-forced scoring of each case on one arm (one engine per case; run after kld-prep). Writes $O/kld/<case>/<ARM>.scores.tsv
. /root/hawkeye3/tools/hawkeye3/env.sh; ARM=$1; shift
for c in "$@"; do
  d=$O/kld/$c; mkdir -p $d/$ARM; n=$(( $(wc -w < $d/ids.txt) + 2048 ))
  fp=""; env_extra=""; [ ${ARM:0:1} != A ] && fp="--indexer-fp8"; [ $ARM = B ] && env_extra="BASALT_QSA_FP8_BUDGET_MULT=1"; [ $ARM = C ] && env_extra="BASALT_QSA_FP8_BUDGET_MULT=2"
  env $env_extra $PY /root/hawkeye3/tools/wildfire/serve_stdin.py --gen "$(cat $d/gen.txt)" --ids-file $d/ids.txt --out-dir $d/$ARM --timeout 900 --require-done --require-file $d/$ARM/scores.tsv -- $ENG/bin/basalt --serve --model $PACK --kv nvfp4 --max-context $n --spec 0 --gpu 0 $fp --ppl-out $d/$ARM/scores.tsv
  rc=$?; echo "kld $ARM $c rc=$rc"; cp $d/$ARM/scores.tsv $d/$ARM.scores.tsv 2>/dev/null
done
