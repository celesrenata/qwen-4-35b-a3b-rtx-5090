# CROWN CR-07 Tier 0 (gpuq job on esnixi): kv_stream_parity and kv_nvfp4_parity from the crown-mem tests output, hash-gated (crown.env).
# Verdict pass only when both exit 0 AND their own result lines say so (the same lines job_lv01_smoke.sh requires for kv_stream_parity).
HERE=/var/lib/foxfire/crown/mem/jobs
. $HERE/crown.env
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
O=/var/lib/foxfire/crown/mem/parity/$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
for t in kv_stream_parity kv_nvfp4_parity; do
  want=$(grep "^CROWN_TESTS_${t}_SHA256=" $HERE/crown.env | cut -d= -f2); got=$(sha256sum $CROWN_TESTS/bin/$t | cut -d" " -f1)
  [ "$got" = "$want" ] || { echo "$t hash mismatch: $got" | tee -a $O/hash.txt; exit 2; }
  echo "$t sha256 $got" | tee -a $O/hash.txt
done
$CROWN_TESTS/bin/kv_stream_parity > $O/kv_stream_parity.out 2>&1; R1=$?
$CROWN_TESTS/bin/kv_nvfp4_parity > $O/kv_nvfp4_parity.out 2>&1; R2=$?
tail -25 $O/kv_stream_parity.out; tail -8 $O/kv_nvfp4_parity.out
$SERVE_PY/bin/python3 - $O $R1 $R2 > $GPUQ_JOB_DIR/verdict <<'PY'
import re, sys
o, r1, r2 = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
t = open(o + "/kv_stream_parity.out").read(); u = open(o + "/kv_nvfp4_parity.out").read()
need = [r"nvfp4: \d+ batches.*, 0 failures", r"nvfp4 ring restore: identical", r"nvfp4 ring save: identical",
        r"nvfp4 rejected tail round 0 \(speculative\): identical", r"nvfp4 rejected tail round 1 \(overwritten\): identical",
        r"segments nvfp4: \d+ windows.*; 0 failures", r"nvfp4 union: \d+ rounds of 8 rows.*overflow 0, 0 failures",
        r"q4_0 union: \d+ rounds of 8 rows.*overflow 0, 0 failures", r"segments int8: \d+ windows.*; 0 failures"]
a = r1 == 0 and t.rstrip().endswith("PASS") and all(re.search(p, t) for p in need) and "DIFFERS" not in t
b = r2 == 0 and "=== kv_nvfp4_parity: ALL TESTS PASSED SUCCESSFULLY! ===" in u and "FAIL" not in u
print("pass" if a and b else "fail")
PY
echo "kv_stream_parity exit $R1, kv_nvfp4_parity exit $R2; job verdict: $(cat $GPUQ_JOB_DIR/verdict)"
exit 0
