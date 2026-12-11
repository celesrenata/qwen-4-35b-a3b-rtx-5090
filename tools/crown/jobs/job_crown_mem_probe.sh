# CROWN CR-07 item 2 (gpuq job on esnixi): kv_host_vmm_probe on the real driver. Reads $HERE/crown.env (CROWN_ENGINE, CROWN_ENGINE_SHA256,
# CROWN_TESTS, CROWN_TESTS_PROBE_SHA256). The verdict is the probe's own: exit 0, its final "VERDICT pass (0 failures)" line, no FAIL line.
HERE=/var/lib/foxfire/crown/mem/jobs
. $HERE/crown.env
O=/var/lib/foxfire/crown/mem/probe/$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
P=$CROWN_TESTS/bin/kv_host_vmm_probe
got=$(sha256sum $P | cut -d" " -f1)
[ "$got" = "$CROWN_TESTS_PROBE_SHA256" ] || { echo "probe hash mismatch: $got" | tee $O/hash.txt; exit 2; }
echo "probe $P sha256 $got" | tee $O/hash.txt
$P > $O/probe.out 2>&1; rc=$?
cat $O/probe.out
if [ $rc = 0 ] && tail -1 $O/probe.out | grep -qx "VERDICT pass (0 failures)" && ! grep -q "^FAIL" $O/probe.out; then echo pass > $GPUQ_JOB_DIR/verdict; fi
echo "probe exit $rc; job verdict: $(cat $GPUQ_JOB_DIR/verdict)"
exit 0
