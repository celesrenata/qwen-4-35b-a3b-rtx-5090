# CROWN step 2 confirmation: the mixed-context point of job_crown_rc_bundle_mix.sh on the final candidate (crown-rc = step 1 + bundle B, no gates) against the step 1 control, interleaved twice, new first. Same shape and flags as crown-mem's job_crown_mem_cap_mix_8x1m_8x256k_dflash.sh
# (8 x 1M + 8 x 256K slots, dflash8, 20480 hot cells, 60 GiB host pool), generation shortened to 8000 tokens per session. basin_capacity.py's own result.json (status, exact occupancy,
# decode_tokps_overlap_total) is read; the job is pass when every run's status is pass; the rates are compared in decision.json by the reader.
HERE=/var/lib/foxfire/crown/mem/jobs
. /var/lib/foxfire/crown/rc/jobs/crown_rc3.env   # CROWN_RC (step 1 control), CROWN_RC3 (final candidate: crown-rc + bundle B)
. $HERE/crown.env
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
O=/var/lib/foxfire/crown/rc/run-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
g1=$(sha256sum $CROWN_RC/bin/basalt | cut -d" " -f1); g2=$(sha256sum $CROWN_RC3/bin/basalt | cut -d" " -f1)
if [ "$g1" != "$CROWN_RC_SHA256" ] || [ "$g2" != "$CROWN_RC3_SHA256" ]; then echo "engine hash mismatch: crown-rc $g1 crown-rc (final) $g2" | tee $O/hash.txt; exit 2; fi
echo "crown-rc (ctl) sha256 $g1; crown-rc (final) sha256 $g2" | tee $O/hash.txt
for r in 1 2; do for arm in new:$CROWN_RC3 ctl:$CROWN_RC; do
  n=${arm%%:*}; e=${arm#*:}; mkdir -p $O/$n-r$r
  $SERVE_PY/bin/python3 $HERE/basin_capacity.py --engine $e --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $O/$n-r$r --tag mix-$n-r$r \
    --slot-contexts 1048576x8,262144x8 --spec dflash8 --indexer fp8 --kv-resident 20480 --kv-ram-pool-mib 61440 --reserve 128 --gen 8000 --model $HERE/data_gpu_model.json > $O/$n-r$r/stdout.txt 2>&1
  echo "$n r$r rc $?: $(grep ^RESULT $O/$n-r$r/stdout.txt)"
done; done
$SERVE_PY/bin/python3 - $O > $GPUQ_JOB_DIR/verdict <<'PY'
import json, sys, statistics
o = sys.argv[1]; bad = []; rates = {"ctl": [], "new": []}
for n in ("ctl", "new"):
    for r in (1, 2):
        try: j = json.load(open(f"{o}/{n}-r{r}/result.json"))
        except Exception as ex: bad.append(f"{n} r{r}: {ex}"); continue
        if j["status"] != "pass": bad.append(f"{n} r{r}: status {j['status']} {j.get('why')}")
        rates[n].append(j.get("decode_tokps_overlap_total"))
json.dump(rates, open(f"{o}/rates.json", "w"))
print("rates", rates, file=sys.stderr)
for x in bad: print("grader:", x, file=sys.stderr)
print("fail" if bad else "pass")
PY
echo "job verdict: $(cat $GPUQ_JOB_DIR/verdict)"
exit 0
