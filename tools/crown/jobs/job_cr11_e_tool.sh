. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# CROWN CR11 family E screen, stage 1 (shared body of job_cr11_e{1,2}_tool.sh; the caller sets ENAME = E1 or E2): the four critical tool tasks (toolcall-act1-026, act1-027,
# refuse-001, ask-011) at --kv int8, two repeats each, for the candidate pack (E_PACK of cr11_<ename>.env) and the control cell, pack A (crown-final/R0-dense-q8-dflash2.basalt),
# on the engine basalt-crown-rc-k8v5 (FP32 indexer, --spec 0, greedy). Harness: the Gate v2 run_v2_agent.py copied unchanged from /var/lib/foxfire/revised; the only edit is
# v2_engine.py's two pack paths (tag R0 = the CONTROL pack A, tag KV = the candidate; the tag names are the harness's). The corpus is a directory of symlinks to the four task files.
# Grading is not done here: tools/crown/cr11_e_screen_report.py grades the rows raw (grade_toolcall_v3 on the trace as produced) and permission-filtered
# (replay_permissions.guarded_loop) separately. Verdict `pass` when the hashes match, every cell and repeat wrote 4 rows, and the engine command lines sampled while the
# cells ran show each pack with --kv int8. The counts are the measurement and do not decide the verdict.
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
D=/var/lib/foxfire/crown/cr11/e-tool-$ENAME-$(basename $GPUQ_JOB_DIR)
rm -rf $D; mkdir -p $D/corpus/toolcall; cd $D
for t in act1-026 act1-027 refuse-001 ask-011; do ln -s $S/corpus/toolcall/toolcall-$t.json corpus/toolcall/toolcall-$t.json; done
sha256sum $S/corpus/toolcall/toolcall-act1-026.json $S/corpus/toolcall/toolcall-act1-027.json $S/corpus/toolcall/toolcall-refuse-001.json $S/corpus/toolcall/toolcall-ask-011.json $CTL $CAND $ENG/bin/basalt > $D/hashes.sha256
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
( while true; do pgrep -af "bin/basalt --serve" >> $D/argv.raw; sleep 4; done ) &
POLL=$!
for REP in 1 2; do for TAG in R0 KV; do
  python3 scripts/run_v2_agent.py tool --tag $TAG --rep $REP --out $D/int8 --engine $ENG --kv int8 --corpus $D/corpus > $D/run-int8-$TAG-rep$REP.log 2>&1 || rc=1
done; done
kill $POLL 2>/dev/null
sort -u $D/argv.raw > $D/argv.txt
python3 - "$D" $rc "$CTL" "$CAND" > $GPUQ_JOB_DIR/verdict <<'PY'
import json, pathlib, sys
d, rc, ctl, cand = pathlib.Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4]
ok = rc == 0
argv = (d / "argv.txt").read_text().splitlines() if (d / "argv.txt").exists() else []
for tag, pack in (("R0", ctl), ("KV", cand)):
    ok = ok and any(f"--model {pack}" in l and "--kv int8 " in l for l in argv)
    for rep in (1, 2):
        f = d / "int8" / f"tool-{tag}-rep{rep}.jsonl"
        rows = [json.loads(l) for l in f.read_text().splitlines() if l.strip()] if f.exists() else []
        ok = ok and len(rows) == 4 and len({r["id"] for r in rows}) == 4
        e = d / "int8" / f"engine-tool-{tag}-rep{rep}" / "engine.err"
        ok = ok and e.exists() and "experts" in e.read_text()
print("pass" if ok else "fail")
PY
cp $D/hashes.sha256 $D/v2_engine.diff $D/argv.txt $GPUQ_JOB_DIR/ 2>/dev/null
mkdir -p $GPUQ_JOB_DIR/int8
cp $D/int8/*.jsonl $GPUQ_JOB_DIR/int8/
exit 0
