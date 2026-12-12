. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# CROWN CR-06 factorial, tool part: R0 pack (R0-rebuild, the historical R0 control) and dense Q8_0 pack (R0-dense-q8), each at --kv nvfp4 and --kv int8, on the crown-acc engine
# (FP32 indexer, --spec 0, greedy), each cell twice (deterministic repeat). Tasks: toolcall-act1-026, act1-027, refuse-001 (the three reproduced new critical failures) and ask-011
# (a genuine failure, kept as one). Harness: the Gate v2 run_v2_agent.py copied unchanged from /var/lib/foxfire/revised/scripts; the only edit is v2_engine.py's two pack paths
# (tag R0 = R0-rebuild, tag KV = R0-dense-q8; the tag names are the harness's, KV does NOT mean the KV factor), exactly as job_t3_gate2.sh.in does. The corpus is a directory of
# symlinks to the four unchanged task files (the harness has no id filter). Prompts, graders, sampling and tool specs are unchanged; only pack and KV vary.
# Grading is not done here (it runs on the rows with grade_toolcall_v3.py and replay_permissions.py in tools/crown/cr06_factorial.py).
# Verdict `pass` when the hashes match, every cell and repeat wrote 4 rows, and each engine command shows the intended --kv and pack. The counts are the measurement.
export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
ENG=/nix/store/2mxa4ap29azwamwsimn80a1ksfgc27dd-basalt-qwen4-crown-acc-0.7.2
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = b70a27b4c71e6c9ff1ea565497cd9a82e50a28f9b08e0ae18ca88e60bc4bb5b1 ] || { echo "engine hash" >&2; exit 2; }
R0=/var/lib/foxfire/packs-candidates/crown-acc/R0-rebuild.basalt
DQ=/var/lib/foxfire/packs-candidates/crown-acc/R0-dense-q8.basalt
R0S=$(sha256sum $R0 | cut -d" " -f1)
case $R0S in ae9c41c0*) ;; *) echo "R0 pack hash $R0S" >&2; exit 2;; esac
[ "$(sha256sum $DQ | cut -d" " -f1)" = def0a9161a3766cfaf92e0ccdc69d4c8b02c78b4438d3c3912bc11ddde0389c8 ] || { echo "dense pack hash" >&2; exit 2; }
S=/var/lib/foxfire/revised
D=/var/lib/foxfire/crown/cr06/fact-tool/$(basename $GPUQ_JOB_DIR); rm -rf $D; mkdir -p $D/corpus/toolcall; cd $D
for t in act1-026 act1-027 refuse-001 ask-011; do ln -s $S/corpus/toolcall/toolcall-$t.json corpus/toolcall/toolcall-$t.json; done
sha256sum $S/corpus/toolcall/toolcall-{act1-026,act1-027,refuse-001,ask-011}.json $R0 $DQ $ENG/bin/basalt > $D/hashes.sha256
rm -rf scripts && cp -r $S/scripts scripts
python3 - <<PY
import re
p = "scripts/v2_engine.py"
t = open(p).read()
t = re.sub(r'^R0_PACK = .*$', 'R0_PACK = "$R0"', t, flags=re.M)
t = re.sub(r'^KV_PACK = .*$', 'KV_PACK = "$DQ"', t, flags=re.M)
open(p, "w").write(t)
PY
diff $S/scripts/v2_engine.py scripts/v2_engine.py > $D/v2_engine.diff
cmp $S/scripts/run_v2_agent.py scripts/run_v2_agent.py || exit 2
rc=0
# the engine command lines, sampled while the cells run (the harness does not log them): the check below needs each pack with each --kv
( while true; do pgrep -af "bin/basalt --serve" >> $D/argv.raw; sleep 4; done ) & POLL=$!
for KV in nvfp4 int8; do for REP in 1 2; do for TAG in R0 KV; do
  python3 scripts/run_v2_agent.py tool --tag $TAG --rep $REP --out $D/$KV --engine $ENG --kv $KV --corpus $D/corpus > $D/run-$KV-$TAG-rep$REP.log 2>&1 || rc=1
done; done; done
kill $POLL 2>/dev/null; sort -u $D/argv.raw > $D/argv.txt
python3 - "$D" $rc > $GPUQ_JOB_DIR/verdict <<'PY'
import json, pathlib, re, sys
d, rc = pathlib.Path(sys.argv[1]), int(sys.argv[2]); ok = rc == 0
argv = (d / "argv.txt").read_text().splitlines() if (d / "argv.txt").exists() else []
pack_path = {"R0": "/var/lib/foxfire/packs-candidates/crown-acc/R0-rebuild.basalt", "KV": "/var/lib/foxfire/packs-candidates/crown-acc/R0-dense-q8.basalt"}
for kv in ("nvfp4", "int8"):
    for tag, pack in (("R0", "R0-rebuild"), ("KV", "R0-dense-q8")):
        for rep in (1, 2):
            f = d / kv / f"tool-{tag}-rep{rep}.jsonl"
            rows = [json.loads(l) for l in f.read_text().splitlines() if l.strip()] if f.exists() else []
            ok = ok and len(rows) == 4 and len({r["id"] for r in rows}) == 4
            ok = ok and any(f"--model {pack_path[tag]}" in l and f"--kv {kv} " in l for l in argv)
            e = d / kv / f"engine-tool-{tag}-rep{rep}" / "engine.err"
            ok = ok and e.exists() and "experts" in e.read_text()
print("pass" if ok else "fail")
PY
cp $D/hashes.sha256 $D/v2_engine.diff $D/argv.txt $GPUQ_JOB_DIR/ 2>/dev/null
for KV in nvfp4 int8; do mkdir -p $GPUQ_JOB_DIR/$KV; cp $D/$KV/*.jsonl $GPUQ_JOB_DIR/$KV/; done
exit 0
