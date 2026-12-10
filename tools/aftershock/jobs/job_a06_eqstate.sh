. /var/lib/foxfire/aftershock/jobs/a06/job_a06_common.sh
# AS-06 committed outputs and state: spec_probe2 (greedy hashes + throughput, spec0 and dflash8, 5 kinds, concurrency 1 and 6) for every
# arm; state_probe under DFlash2 (isolation, parked reuse, cancel, retrieval) for A, Fbal, Fmax.
# Verdict: pass when every arm produced a probe and the three state probes ran (the comparisons are made offline from the files).
B=$A6/eq; rm -rf $B $A6/state; mkdir -p $B $A6/state
for a in A B D E700 E128 Fbal Fmax; do
  ( V="$(arm_env $a)"; [ -n "$V" ] && export $V; X="$(arm_extra $a)"
    $SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --engine $(arm_engine $a) --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $B/$a \
      --modes spec0,dflash8 --kinds text,code,reasoning,json,tool --conc 1,6 --nreq 8 ${X:+"--extra=$X"} ) || true
done
for a in A Fbal Fmax; do
  ( V="$(arm_env $a)"; [ -n "$V" ] && export $V; X="$(arm_extra $a)"
    $SERVE_PY/bin/python3 /var/lib/foxfire/aftershock/state_probe.py --engine $(arm_engine $a) --serve-py $SERVE_PY --pack $KVP --out $A6/state/$a \
      --spec 8 --drafter dflash2 ${X:+"--extra=$X"} ) || true
done
ok=pass
for a in A B D E700 E128 Fbal Fmax; do [ -s $B/$a/probe.json ] || ok=fail; done
for a in A Fbal Fmax; do [ -s $A6/state/$a/state.json ] || ok=fail; done
echo $ok > $GPUQ_JOB_DIR/verdict
exit 0
