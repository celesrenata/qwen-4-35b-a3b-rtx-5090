. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# CROWN CR11 FEAT-004 behavioral qualification body (sourced by job_cr11_q_<mode>_<role>[_<fam>].sh, which set MODE, ROLE, FAM, KV).
#   MODE gate : the Gate v2 corpus (/var/lib/foxfire/revised/corpus: 181 tool tasks, 340 coding tasks, likelihood ids from gate2/g1/gate/ids.json), reported as requalification.
#   MODE held : the committed held-out manifest (sha256 7772eb52..., staged in cr06/heldout-stage, materialized and prepared exactly as job_cr06_heldout.sh does).
#   ROLE ctl  : R0 control (R0-rebuild, its own KV nvfp4): likelihood R0 and R0b (determinism, KLD must be 0), tool rep1, coding rep1. Written once to q/<mode>-ctl and reused by the candidates.
#   ROLE cand : candidate FAM (pack crown-final/R0-dense-q8-dflash2.basalt) at its KV: likelihood, tool rep1 and rep2 (deterministic repeat), coding rep1; the control rows are taken from q/<mode>-ctl.
# Engine basalt-crown-rc-k8v5, FP32 indexer, greedy, --spec 0 (the Gate v2 harness default; speculative equality and acceptance are FEAT-002 evidence). Gate v2 scripts are copied unchanged from
# /var/lib/foxfire/revised/scripts; the only edit is v2_engine.py's pack paths (tag R0 = R0-rebuild, tag KV = the candidate pack; tag names are the harness's). Grading (v3 raw and permission-filtered) is done afterwards
# on the copied rows by tools/crown/cr11_qual_report.py. Verdict `pass` = hash gates hold, every part wrote all its rows, determinism valid (ctl), engine command lines show the intended pack and --kv.
# The counts are the measurement and do not decide the verdict. Failures are never used to tune anything.
export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
. /var/lib/foxfire/crown/cr11/jobs/cr11.env
ENG=$CR11_ENGINE
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = $CR11_ENGINE_SHA256 ] || { echo "engine hash" >&2; exit 2; }
R0=/var/lib/foxfire/packs-candidates/crown-acc/R0-rebuild.basalt
CAND=$CR11_PACK
R0S=$(sha256sum $R0 | cut -d" " -f1)
case $R0S in ae9c41c0*) ;; *) echo "R0 pack hash $R0S" >&2; exit 2;; esac
[ "$(sha256sum $CAND | cut -d" " -f1)" = $CR11_PACK_SHA256 ] || { echo "candidate pack hash" >&2; exit 2; }
S=/var/lib/foxfire/revised
Q=/var/lib/foxfire/crown/cr11/q
CTLD=$Q/$MODE-ctl
if [ $ROLE = ctl ]; then D=$CTLD; else D=$Q/$MODE-$FAM-$(basename $GPUQ_JOB_DIR); fi
rm -rf $D; mkdir -p $D/gate/agent; cd $D
if [ $ROLE = cand ]; then
  [ -e $CTLD/ctl.done ] || { echo "control run $CTLD not finished" >&2; exit 2; }
  cp $CTLD/pack.sha256 $D/ctl_pack.sha256
fi
if [ $MODE = held ]; then
  STAGE=/var/lib/foxfire/crown/cr06/heldout-stage/heldout
  [ "$(sha256sum $STAGE/manifest.json | cut -d" " -f1)" = 17d9f94de4311526b27fa117a750b182e86bfbe0bad500a5e190ca27f539f56b ] || { echo "staged manifest differs" >&2; exit 2; }
  python3 $STAGE/materialize.py $STAGE/manifest.json $STAGE/corpus $D/corpus > $D/materialize.txt 2>&1 || { cat $D/materialize.txt >&2; exit 2; }
  case "$(cat $D/materialize.txt)" in *"manifest_sha256 7772eb52acd38e8251d44b32261d021caaec4265413785ca6fff73842a193c23"*) ;; *) echo "manifest_sha256 differs" >&2; exit 2;; esac
  CORPUS=$D/corpus
else
  CORPUS=$S/corpus
fi
NTOOL=$(ls $CORPUS/toolcall | wc -l); NCODE=$(ls $CORPUS/coding | wc -l); echo "tool tasks $NTOOL coding tasks $NCODE"
rm -rf scripts && cp -r $S/scripts scripts
python3 - <<PY
import re
p = "scripts/v2_engine.py"
t = open(p).read()
t = re.sub(r'^R0_PACK = .*$', 'R0_PACK = "$R0"', t, flags=re.M)
t = re.sub(r'^KV_PACK = .*$', 'KV_PACK = "$CAND"', t, flags=re.M)
open(p, "w").write(t)
PY
diff $S/scripts/v2_engine.py scripts/v2_engine.py > $D/v2_engine.diff
cmp $S/scripts/score_v2.py scripts/score_v2.py || exit 2
sha256sum $R0 $CAND $ENG/bin/basalt > $D/pack.sha256
G=$D/gate; rc=0
if [ $MODE = held ]; then
  python3 scripts/likelihood_index.py > $D/likelihood_index.txt 2>&1 || rc=1
  python3 scripts/prep_v2.py --corpus $CORPUS --out $G > $D/prep.txt 2>&1 || rc=1
else
  cp /var/lib/foxfire/crown/gate2/g1/gate/ids.json $G/ids.json; sha256sum $G/ids.json > $D/ids.sha256
fi
( while true; do pgrep -af "bin/basalt --serve" >> $D/argv.raw; sleep 4; done ) & POLL=$!
tf() { python3 scripts/run_v2_tf.py "$@" --engine $ENG --out $G >> $D/tf.log 2>&1 || rc=1; }
ag() { python3 scripts/run_v2_agent.py "$@" --engine $ENG --out $G/agent --corpus $CORPUS >> $D/agent.log 2>&1 || rc=1; }
if [ $ROLE = ctl ]; then
  tf primary --tag R0 --pack R0 --kv nvfp4 --ids $G/ids.json
  tf primary --tag R0b --pack R0 --kv nvfp4 --ids $G/ids.json
  python3 scripts/gate_report.py determinism $G --out $G/determinism.json || rc=1
  ag tool --tag R0 --rep 1 --kv nvfp4
  ag coding --tag R0 --rep 1 --kv nvfp4
else
  mkdir -p $G/R0 $G/R0b
  cp -r $CTLD/gate/R0/. $G/R0/; cp -r $CTLD/gate/R0b/. $G/R0b/; cp $CTLD/gate/determinism.json $G/
  cp $CTLD/gate/agent/tool-R0-rep1.jsonl $CTLD/gate/agent/coding-R0-rep1.jsonl $G/agent/
  tf primary --tag KV --pack KV --kv $KV --ids $G/ids.json
  ag tool --tag KV --rep 1 --kv $KV
  ag tool --tag KV --rep 2 --kv $KV
  ag coding --tag KV --rep 1 --kv $KV
  python3 scripts/gate_report.py likelihood $G --out $G/likelihood.json || rc=1
  python3 scripts/gate_report.py tool $G --corpus $CORPUS --out $G/tool_v2.json || rc=1
  python3 scripts/gate_report.py coding $G --corpus $CORPUS --out $G/coding.json || rc=1
fi
kill $POLL 2>/dev/null; sort -u $D/argv.raw > $D/argv.txt
python3 - "$D" $rc $NTOOL $NCODE $ROLE "$R0" "$CAND" "${KV:-nvfp4}" > $GPUQ_JOB_DIR/verdict <<'PY'
import json, pathlib, sys
d, rc, nt, nc, role, r0, cand, kv = pathlib.Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5], sys.argv[6], sys.argv[7], sys.argv[8]
g = d / "gate"; ok = rc == 0
det = json.loads((g / "determinism.json").read_text()) if (g / "determinism.json").exists() else {}
ok = ok and det.get("valid") is True and det.get("missing_items") == 0
ids = json.loads((g / "ids.json").read_text())["items"]
tags = ["R0", "R0b"] if role == "ctl" else ["KV"]
for tag in tags:
    miss = [i["key"] for i in ids if not (g / tag / "primary" / f"tf_{i['key']}.tsv").exists() or (g / tag / "primary" / f"tf_{i['key']}.tsv").stat().st_size == 0]
    ok = ok and not miss
def rows(p): return sum(1 for l in (g / "agent" / p).read_text().splitlines() if l.strip()) if (g / "agent" / p).exists() else -1
want = (("tool-R0-rep1.jsonl", nt), ("coding-R0-rep1.jsonl", nc)) if role == "ctl" else (("tool-KV-rep1.jsonl", nt), ("tool-KV-rep2.jsonl", nt), ("coding-KV-rep1.jsonl", nc))
for f, n in want: ok = ok and rows(f) == n
argv = (d / "argv.txt").read_text().splitlines() if (d / "argv.txt").exists() else []
pk, k = (r0, "nvfp4") if role == "ctl" else (cand, kv)
ok = ok and any(f"--model {pk} " in l and f"--kv {k} " in l for l in argv)
if role == "cand":
    for f in ("likelihood.json", "tool_v2.json", "coding.json"): ok = ok and (g / f).exists()
else:
    pass
print("pass" if ok else "fail")
PY
[ "$(cat $GPUQ_JOB_DIR/verdict)" = pass ] && [ $ROLE = ctl ] && touch $D/ctl.done
mkdir -p $GPUQ_JOB_DIR/gate/agent
cp $D/pack.sha256 $D/v2_engine.diff $D/argv.txt $D/materialize.txt $D/prep.txt $D/likelihood_index.txt $D/ids.sha256 $D/ctl_pack.sha256 $GPUQ_JOB_DIR/ 2>/dev/null
cp $G/determinism.json $G/likelihood.json $G/tool_v2.json $G/coding.json $G/ids.json $GPUQ_JOB_DIR/gate/ 2>/dev/null
cp $G/agent/*.jsonl $G/agent/coding-grade-*.json $GPUQ_JOB_DIR/gate/agent/ 2>/dev/null
exit 0
