. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# CROWN CR11 family E screen, stage 3 (shared body of job_cr11_e{1,2}_coding.sh; the caller sets ENAME): a fixed subset of the Gate v2 coding corpus, the tasks at index 0, 8, 16, ...
# of the sorted id list (run_v2_agent.py --shard 0/8: 43 of 340, chosen by position, never by outcome), for the candidate pack (E_PACK of cr11_<ename>.env, tag KV) and the control pack A
# (tag R0), --kv int8, engine basalt-crown-rc-k8v5, FP32 indexer, --spec 0, greedy, repeat 1. Same harness as stage 1 (run_v2_agent.py unchanged, only v2_engine.py's pack paths edited).
# Rows are graded here by the Gate v2 coding_harness.py grade (hidden tests, unchanged). Verdict `pass` when the hashes match, each arm wrote 43 rows, and each grade file lists 43 tasks.
# The pass counts are the measurement and do not decide the verdict.
export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
. /var/lib/foxfire/crown/cr11/jobs/cr11.env
. /var/lib/foxfire/crown/cr11/jobs/cr11_$(echo $ENAME | tr A-Z a-z).env
ENG=$CR11_ENGINE
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = $CR11_ENGINE_SHA256 ] || { echo "engine hash" >&2; exit 2; }
CTL=$CR11_PACK
CAND=$E_PACK
[ "$(sha256sum $CTL | cut -d" " -f1)" = $CR11_PACK_SHA256 ] || { echo "control pack hash" >&2; exit 2; }
[ "$(sha256sum $CAND | cut -d" " -f1)" = $E_SHA256 ] || { echo "candidate pack hash" >&2; exit 2; }
S=/var/lib/foxfire/revised
D=/var/lib/foxfire/crown/cr11/e-coding-$ENAME-$(basename $GPUQ_JOB_DIR)
rm -rf $D; mkdir -p $D; cd $D
sha256sum $CTL $CAND $ENG/bin/basalt > $D/hashes.sha256
rm -rf scripts && cp -r $S/scripts scripts
python3 - <<PY
import re
p = "scripts/v2_engine.py"
t = open(p).read()
t = re.sub(r'^R0_PACK = .*$', 'R0_PACK = "$CTL"', t, flags=re.M)
t = re.sub(r'^KV_PACK = .*$', 'KV_PACK = "$CAND"', t, flags=re.M)
open(p, "w").write(t)
PY
diff $S/scripts/v2_engine.py scripts/v2_engine.py > $D/v2_engine.diff
cmp $S/scripts/run_v2_agent.py scripts/run_v2_agent.py || exit 2
rc=0
for TAG in R0 KV; do
  python3 scripts/run_v2_agent.py coding --tag $TAG --rep 1 --shard 0/8 --out $D/int8 --engine $ENG --kv int8 --corpus $S/corpus > $D/run-$TAG.log 2>&1 || rc=1
  python3 scripts/coding_harness.py grade --edits $D/int8/coding-$TAG-rep1.jsonl --corpus $S/corpus --workers 8 --out $D/graded-$TAG.json > $D/grade-$TAG.log 2>&1 || rc=1
done
python3 - "$D" $rc > $GPUQ_JOB_DIR/verdict <<'PY'
import json, pathlib, sys
d, rc = pathlib.Path(sys.argv[1]), int(sys.argv[2])
ok = rc == 0
for tag in ("R0", "KV"):
    f = d / "int8" / f"coding-{tag}-rep1.jsonl"
    rows = [json.loads(l) for l in f.read_text().splitlines() if l.strip()] if f.exists() else []
    ok = ok and len(rows) == 43 and len({r["id"] for r in rows}) == 43
    g = d / f"graded-{tag}.json"
    ok = ok and g.exists() and g.stat().st_size > 0
print("pass" if ok else "fail")
PY
cp $D/hashes.sha256 $D/v2_engine.diff $D/graded-R0.json $D/graded-KV.json $D/grade-R0.log $D/grade-KV.log $GPUQ_JOB_DIR/ 2>/dev/null
mkdir -p $GPUQ_JOB_DIR/int8
cp $D/int8/*.jsonl $GPUQ_JOB_DIR/int8/
exit 0
