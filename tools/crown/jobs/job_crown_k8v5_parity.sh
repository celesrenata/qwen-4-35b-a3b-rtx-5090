# CROWN K8V5 Tier 0 (gpuq job on esnixi): the crown-k8v5 tests output, hash-gated (crown-k8v5.env).
# kv_stream_parity (now with k8v5, seg-k8v5 and union-k8v5), kv_nvfp4_parity, kv_k8v5_parity, conversation_snapshot_test and prompt_split_state_test.
# Verdict pass only when every binary exits 0 (77 = skipped counts as fail) AND the programs' own result lines say so.
HERE=/var/lib/foxfire/crown/k8v5/jobs
. $HERE/crown-k8v5.env
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
O=/var/lib/foxfire/crown/k8v5/parity/$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
T="kv_stream_parity kv_nvfp4_parity kv_k8v5_parity conversation_snapshot_test prompt_split_state_test"
for t in $T; do
  want=$(grep "^CROWN_TESTS_${t}_SHA256=" $HERE/crown-k8v5.env | cut -d= -f2); got=$(sha256sum $CROWN_TESTS/bin/$t | cut -d" " -f1)
  [ -n "$want" ] && [ "$got" = "$want" ] || { echo "$t hash mismatch: got $got want $want" | tee -a $O/hash.txt; exit 2; }
  echo "$t sha256 $got" | tee -a $O/hash.txt
done
for t in $T; do $CROWN_TESTS/bin/$t > $O/$t.out 2>&1; echo $? > $O/$t.rc; echo "$t exit $(cat $O/$t.rc)"; tail -4 $O/$t.out; done
$SERVE_PY/bin/python3 - $O > $GPUQ_JOB_DIR/verdict <<'PY'
import re, sys
o = sys.argv[1]
rd = lambda n: open(f"{o}/{n}.out").read()
rc = lambda n: int(open(f"{o}/{n}.rc").read())
t = rd("kv_stream_parity")
need = []
for f in ("nvfp4", "k8v5"):
    need += [rf"(?m)^  {f}: \d+ batches.*, overflow 0, 0 failures", rf"{f} ring restore: identical", rf"{f} ring save: identical",
             rf"{f} rejected tail round 0 \(speculative\): identical", rf"{f} rejected tail round 1 \(overwritten\): identical",
             rf"segments {f}: \d+ windows.*; 0 failures", rf"{f} union: \d+ rounds of 8 rows.*overflow 0, 0 failures"]
need += [r"q4_0 union: \d+ rounds of 8 rows.*overflow 0, 0 failures", r"segments int8: \d+ windows.*; 0 failures"]
a = rc("kv_stream_parity") == 0 and t.rstrip().endswith("PASS") and all(re.search(p, t) for p in need) and "DIFFERS" not in t
b = rc("kv_nvfp4_parity") == 0 and "=== kv_nvfp4_parity: ALL TESTS PASSED SUCCESSFULLY! ===" in rd("kv_nvfp4_parity")
c = rc("kv_k8v5_parity") == 0 and "kv_k8v5_parity: PASS" in rd("kv_k8v5_parity")
d = rc("conversation_snapshot_test") == 0 and re.search(r"conversation_snapshot_test: \d+ checks passed", rd("conversation_snapshot_test")) and "elastic backing: skipped" not in rd("conversation_snapshot_test")
e = rc("prompt_split_state_test") == 0 and "prompt_split_state_test: ok" in rd("prompt_split_state_test")
print("pass" if a and b and c and d and e else "fail")
PY
echo "job verdict: $(cat $GPUQ_JOB_DIR/verdict)"
exit 0
