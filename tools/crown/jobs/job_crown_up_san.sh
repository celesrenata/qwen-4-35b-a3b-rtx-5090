# CROWN FEAT-003 diagnostic: racecheck of mid_chain_parity (1 iteration), crown-up (#2230) vs crown-up without #2230
. /var/lib/foxfire/crown/up/jobs/crown_up.env
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
SAN=/nix/store/v1p0qx8lf90hhsacahl0842mk7rgy5mv-cuda13.3-cuda_sanitizer_api-13.3.75/bin/compute-sanitizer
O=/var/lib/foxfire/crown/up/san-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
export NV_COMPUTE_SANITIZER_MAX_RACECHECK_HAZARDS=200000
for arm in up:$CROWN_TESTS no2230:$CROWN_NO2230_TESTS; do
  n=${arm%%:*}; t=${arm#*:}
  echo "$n $(sha256sum $t/bin/mid_chain_parity)" | tee -a $O/hash.txt
  for tool in racecheck synccheck; do
    s=$(date +%s)
    timeout 3000 $SAN --tool $tool $t/bin/mid_chain_parity 1 > $O/$n.$tool.out 2>&1; rc=$?
    echo "$n $tool rc=$rc $(( $(date +%s) - s ))s: $(grep -E 'SUMMARY' $O/$n.$tool.out | tr '\n' '|') bitwise=$(grep -c 'mid_chain_parity: bitwise' $O/$n.$tool.out)" | tee -a $O/summary.txt
  done
done
echo pass > $GPUQ_JOB_DIR/verdict
