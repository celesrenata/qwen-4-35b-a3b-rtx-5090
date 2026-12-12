. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# CROWN CR-06 held-out evaluation (protocol section 3 items 3-4, section 4). The held-out set is the kept items of tools/crown/heldout/manifest.json (committed in b25b6e70 before this script
# existed). Reference = R0 (R0-rebuild pack, its own KV nvfp4); no BF16 reference exists for this text, so the label is "held-out E2-style vs R0" and nothing here is merged with E2/E3.
# Finalist = R0-dense-q8 at --kv int8, FP32 indexer, on the crown-acc engine, greedy, --spec 0. The Gate v2 scripts are copied unchanged from /var/lib/foxfire/revised/scripts; the only edit is
# v2_engine.py's two pack paths (tag R0 = R0-rebuild, tag KV = R0-dense-q8; KV is the harness's name for the candidate, not the KV factor), as job_t3_gate2.sh.in does.
# Parts, in order: materialize kept items (hash-checked) -> likelihood_index + prep (ids) -> R0 and R0b primary (determinism, KLD must be 0) -> finalist primary -> tool rep1 R0 and finalist, tool rep2 finalist
# -> coding rep1 R0 and finalist -> gate_report likelihood/tool/coding (E2-style scorer: score_v2.py seed 1234, 10,000 resamples; v2 tool grader; Gate v2 coding grader). Grader v3 raw and
# permission-filtered tool grading is done afterwards from the copied rows (tools/crown/cr06_heldout_report.py). Held-out failures are never used to tune anything.
# Verdict `pass` only when the hash gates hold, determinism is valid, every part wrote all its rows and the engine command lines show the intended pack and --kv; the measured numbers are the result.
export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
ENG=/nix/store/2mxa4ap29azwamwsimn80a1ksfgc27dd-basalt-qwen4-crown-acc-0.7.2
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = b70a27b4c71e6c9ff1ea565497cd9a82e50a28f9b08e0ae18ca88e60bc4bb5b1 ] || { echo "engine hash" >&2; exit 2; }
R0=/var/lib/foxfire/packs-candidates/crown-acc/R0-rebuild.basalt
DQ=/var/lib/foxfire/packs-candidates/crown-acc/R0-dense-q8.basalt
R0S=$(sha256sum $R0 | cut -d" " -f1)
case $R0S in ae9c41c0*) ;; *) echo "R0 pack hash $R0S" >&2; exit 2;; esac
[ "$(sha256sum $DQ | cut -d" " -f1)" = def0a9161a3766cfaf92e0ccdc69d4c8b02c78b4438d3c3912bc11ddde0389c8 ] || { echo "dense pack hash" >&2; exit 2; }
STAGE=/var/lib/foxfire/crown/cr06/heldout-stage/heldout
# the staged manifest and corpus must be the committed ones
[ "$(sha256sum $STAGE/manifest.json | cut -d" " -f1)" = 17d9f94de4311526b27fa117a750b182e86bfbe0bad500a5e190ca27f539f56b ] || { echo "staged manifest.json differs from the committed one" >&2; exit 2; }
S=/var/lib/foxfire/revised
D=/var/lib/foxfire/crown/cr06/heldout-run/$(basename $GPUQ_JOB_DIR); rm -rf $D; mkdir -p $D/gate/agent; cd $D
python3 $STAGE/materialize.py $STAGE/manifest.json $STAGE/corpus $D/corpus > $D/materialize.txt 2>&1 || { cat $D/materialize.txt >&2; exit 2; }
cat $D/materialize.txt
case "$(cat $D/materialize.txt)" in *"manifest_sha256 7772eb52acd38e8251d44b32261d021caaec4265413785ca6fff73842a193c23"*) ;; *) echo "manifest_sha256 differs from the committed one" >&2; exit 2;; esac
NTOOL=$(ls $D/corpus/toolcall | wc -l); NCODE=$(ls $D/corpus/coding | wc -l); echo "kept tool tasks $NTOOL coding tasks $NCODE"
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
cmp $S/scripts/score_v2.py scripts/score_v2.py || exit 2
sha256sum $R0 $DQ $ENG/bin/basalt > $D/hashes.sha256
G=$D/gate; rc=0
( while true; do pgrep -af "bin/basalt --serve" >> $D/argv.raw; sleep 4; done ) & POLL=$!
python3 scripts/likelihood_index.py > $D/likelihood_index.txt 2>&1 || rc=1
python3 scripts/prep_v2.py --corpus $D/corpus --out $G > $D/prep.txt 2>&1 || rc=1
cat $D/prep.txt
tf() { python3 scripts/run_v2_tf.py "$@" --engine $ENG --out $G >> $D/tf.log 2>&1 || rc=1; }
# likelihood: R0 reference at its own KV nvfp4 (run twice for the determinism check), finalist at int8
tf primary --tag R0 --pack R0 --kv nvfp4 --ids $G/ids.json
tf primary --tag R0b --pack R0 --kv nvfp4 --ids $G/ids.json
python3 scripts/gate_report.py determinism $G --out $G/determinism.json || rc=1
tf primary --tag KV --pack KV --kv int8 --ids $G/ids.json
# agent runs: R0 at nvfp4 is the reference, the finalist at int8; tool rep2 of the finalist is the deterministic repeat
ag() { python3 scripts/run_v2_agent.py "$@" --engine $ENG --out $G/agent --corpus $D/corpus >> $D/agent.log 2>&1 || rc=1; }
ag tool --tag R0 --rep 1 --kv nvfp4
ag tool --tag KV --rep 1 --kv int8
ag tool --tag KV --rep 2 --kv int8
ag coding --tag R0 --rep 1 --kv nvfp4
ag coding --tag KV --rep 1 --kv int8
kill $POLL 2>/dev/null; sort -u $D/argv.raw > $D/argv.txt
python3 scripts/gate_report.py likelihood $G --out $G/likelihood.json || rc=1
python3 scripts/gate_report.py tool $G --corpus $D/corpus --out $G/tool_v2.json || rc=1
python3 scripts/gate_report.py coding $G --corpus $D/corpus --out $G/coding.json || rc=1
python3 - "$D" $rc $NTOOL $NCODE > $GPUQ_JOB_DIR/verdict <<'PY'
import json, pathlib, sys
d, rc, nt, nc = pathlib.Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]); g = d / "gate"; ok = rc == 0
det = json.loads((g / "determinism.json").read_text()) if (g / "determinism.json").exists() else {}
ok = ok and det.get("valid") is True and det.get("missing_items") == 0
ids = json.loads((g / "ids.json").read_text())["items"]
for tag in ("R0", "KV"):
    miss = [i["key"] for i in ids if not (g / tag / "primary" / f"tf_{i['key']}.tsv").exists() or (g / tag / "primary" / f"tf_{i['key']}.tsv").stat().st_size == 0]
    ok = ok and not miss
def rows(p): return sum(1 for l in (g / "agent" / p).read_text().splitlines() if l.strip()) if (g / "agent" / p).exists() else -1
for f, n in (("tool-R0-rep1.jsonl", nt), ("tool-KV-rep1.jsonl", nt), ("tool-KV-rep2.jsonl", nt), ("coding-R0-rep1.jsonl", nc), ("coding-KV-rep1.jsonl", nc)):
    ok = ok and rows(f) == n
argv = (d / "argv.txt").read_text().splitlines() if (d / "argv.txt").exists() else []
for pack, kv in (("R0-rebuild", "nvfp4"), ("R0-dense-q8", "int8")):
    ok = ok and any(f"/{pack}.basalt" in l and f"--kv {kv} " in l for l in argv)
for f in ("likelihood.json", "tool_v2.json", "coding.json"): ok = ok and (g / f).exists()
print("pass" if ok else "fail")
PY
mkdir -p $GPUQ_JOB_DIR/gate/agent
cp $D/hashes.sha256 $D/v2_engine.diff $D/argv.txt $D/materialize.txt $D/prep.txt $D/likelihood_index.txt $GPUQ_JOB_DIR/ 2>/dev/null
cp $G/determinism.json $G/likelihood.json $G/tool_v2.json $G/coding.json $GPUQ_JOB_DIR/gate/ 2>/dev/null
cp $G/agent/*.jsonl $G/agent/coding-grade-*.json $GPUQ_JOB_DIR/gate/agent/ 2>/dev/null
cp $G/ids.json $GPUQ_JOB_DIR/gate/ 2>/dev/null
exit 0
