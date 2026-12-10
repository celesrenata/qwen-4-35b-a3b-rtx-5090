#!/usr/bin/env python3
"""LV-05: write the gpuq job scripts (tools/leviathan/jobs/job_<tag>.sh).  The tools run from /var/lib/foxfire/leviathan/lv05/tools on esnixi
(copy tools/leviathan/lv05_*.py there first, as root@esnixi).
  ctx   --tag T --ctxs CTX:SEEDS[:TARGET_PROMPT_TOKENS][,...] [--decoys 4] [--reasoning ""] [--max-tokens 96]    the FP32 vs FP8 long-context probe on the AS-06 arm F engine
  trace --tag T --dbg STORE --dbgsha HEX --rnd STORE --rndsha HEX                the four named tasks traced under FP32/FP8 plus the rounding-only
                                                                                 engine on all lost/gained tasks
  qref  --tag T --engine STORE --sha HEX                                         basalt-bench quality suite against the BF16 reference at 34000 context
Each job refuses to run when an engine binary's sha256 differs and writes its verdict (`pass` only when the harness ran and its artifacts are
complete; the FP32/FP8 results are the measurement) to $GPUQ_JOB_DIR/verdict."""
import argparse, pathlib

ARM_F = "/nix/store/7yi0zzqvnbqyqcbnhn8z6hsjzn885gpq-basalt-qwen4-as06-f-0.7.2"
ARM_F_SHA = "dcf154e893d83193d1327252237d97392bad4ccd2055e0b9dd3a441086f3c619"
NAMED = "needle-32-001,toolcall-128-017,toolcall-32-098,toolcall-32-030"
LOST = "codeedit-32-004,needle-32-001,toolcall-128-017,toolcall-32-030,toolcall-32-056,toolcall-32-066,toolcall-32-072,toolcall-32-073,toolcall-32-098,toolcall-32-123"
GAINED = "toolcall-32-005,toolcall-32-042,toolcall-32-046,toolcall-32-059,toolcall-32-062,toolcall-32-081,toolcall-32-089,toolcall-32-106"
HEAD = """. /var/lib/foxfire/nw01/scripts/env_nw01.sh
chk() { [ "$(sha256sum $1/bin/basalt | cut -d" " -f1)" = $2 ] || { echo "hash $1" >&2; exit 2; }; }
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
L=/var/lib/foxfire/leviathan/lv05
PY312=/nix/store/4dr4iyc0j48m4f899afvjrdg39fld7sp-python3-3.12.16-env/bin/python3
"""

ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="c", required=True)
c = sub.add_parser("ctx"); c.add_argument("--tag", required=True); c.add_argument("--ctxs", required=True); c.add_argument("--decoys", default="4"); c.add_argument("--reasoning", default=""); c.add_argument("--max-tokens", default="96"); c.add_argument("--seed-start", default="0")
t = sub.add_parser("trace"); t.add_argument("--tag", required=True)
for k in ("dbg", "dbgsha", "rnd", "rndsha"):
    t.add_argument("--" + k, required=True)
x = sub.add_parser("aux"); x.add_argument("--tag", required=True)
for k in ("dbg", "dbgsha", "rnd", "rndsha"):
    x.add_argument("--" + k, required=True)
q = sub.add_parser("qref"); q.add_argument("--tag", required=True); q.add_argument("--engine", required=True); q.add_argument("--sha", required=True)
a = ap.parse_args()
d = pathlib.Path(__file__).resolve().parent / "jobs"; d.mkdir(exist_ok=True)

if a.c == "ctx":
    runs = ""
    for item in a.ctxs.split(","):
        ctx, seeds, *rest = item.split(":")
        tgt = f" --target {rest[0]}" if rest else ""
        runs += (f'$SERVE_PY/bin/python3 $L/tools/lv05_ctxprobe.py run --engine $E --serve-py $SERVE_PY --pack $KVP --out $B/{ctx} --ctx {ctx} --seeds {seeds}{tgt} '
                 f'--decoys {a.decoys} --arm fp32= --arm fp8=--indexer-fp8' + (f' --reasoning {a.reasoning}' if a.reasoning else '') + f' --max-tokens {a.max_tokens} --seed-start {a.seed_start}' + ' > $B/' + ctx + '.log 2>&1 || true\n')
    body = HEAD + f"""# LV-05 FP32 vs FP8 indexer long-context probe (near-duplicate decoys, lv05_ctxprobe.py) on the AS-06 arm F engine, FP8 at the original selection
# budget (no BASALT_QSA_FP8_BUDGET_MULT).  Contexts {a.ctxs} (ctx:prompts, three graded slots a prompt), decoys {a.decoys}.  One server a (context, arm), same prompts.
# Verdict: pass when the grader's selftest passes and the analysis finds both arms' own banner lines (indexer-fp8 present only on the FP8 arm) and every
# slot graded; the FP32 and FP8 counts are the measurement and do not decide the verdict.
export BASALT_QWEN4_PROMPT_WHOLE=1
export BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
E={ARM_F}
chk $E {ARM_F_SHA}
B=$L/ctx/{a.tag}; rm -rf $B; mkdir -p $B
$SERVE_PY/bin/python3 $L/tools/lv05_ctxprobe.py selftest > $B/selftest.txt 2>&1; st=$?
{runs}$SERVE_PY/bin/python3 $L/tools/lv05_ctxprobe.py analyze $B --out $B/analysis.json > $B/analyze.txt 2>&1; an=$?
cp $B/analysis.json $GPUQ_JOB_DIR/ 2>/dev/null
if [ $st = 0 ] && [ $an = 0 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
"""
    p = d / f"job_{a.tag}.sh"
elif a.c == "trace":
    body = HEAD + f"""# LV-05 targeted trace: the four named L6 tasks ({NAMED}) under FP32 and FP8 (two repetitions each, FP32 stability) on the lv05dbg engine with the
# QSA selection trace and the block-score trace on; then the rounding-only engine (lv05dbgrnd: FP32 storage, E4M3-rounded values) against FP8 on the lost and
# gained tasks.  Verdict: pass when every planned run is complete and carries the engine's own banner and trace magic (lv05_trace_grade.py); the outputs
# and the selection comparison are the measurement.
DBG={a.dbg}
RND={a.rnd}
chk $DBG {a.dbgsha}
chk $RND {a.rndsha}
B=$L/trace; rm -rf $B; mkdir -p $B
W=/root/integ/ink/work/work-qwen4.jsonl.gz
R=$L/tools/lv05_trace_run.py
$SERVE_PY/bin/python3 $R --engine $DBG --serve-py $SERVE_PY --pack $KVP --work $W --out $B/named --tasks {NAMED} --arm fp32= --arm fp8=--indexer-fp8 --repeat 2 > $B/named.log 2>&1 || true
for T in $(echo {NAMED} | tr , ' '); do
  $PY312 $L/tools/lv05_selmatch.py $B/named --task $T --out $B/selmatch-$T.json >> $B/selmatch.log 2>&1 || true
done
ALL={LOST},{GAINED}
$SERVE_PY/bin/python3 $R --engine $DBG --serve-py $SERVE_PY --pack $KVP --work $W --out $B/dbg18 --tasks $ALL --arm fp32= --arm fp8=--indexer-fp8 --windows 64 > $B/dbg18.log 2>&1 || true
$SERVE_PY/bin/python3 $R --engine $RND --serve-py $SERVE_PY --pack $KVP --work $W --out $B/rnd18 --tasks $ALL --arm rnd= --windows 64 > $B/rnd18.log 2>&1 || true
V=$($SERVE_PY/bin/python3 $L/tools/lv05_trace_grade.py $B/named --plan fp32:{NAMED}:2:1 --plan fp8:{NAMED}:2:1 --out $B/grade-named.json 2>$B/grade.err)
V2=$($SERVE_PY/bin/python3 $L/tools/lv05_trace_grade.py $B/dbg18 --plan fp32:$ALL:1:1 --plan fp8:$ALL:1:1 --out $B/grade-dbg18.json 2>>$B/grade.err)
V3=$($SERVE_PY/bin/python3 $L/tools/lv05_trace_grade.py $B/rnd18 --plan rnd:$ALL:1:1 --out $B/grade-rnd18.json 2>>$B/grade.err)
echo "$V $V2 $V3" > $B/verdicts.txt
if [ "$V" = pass ] && [ "$V2" = pass ] && [ "$V3" = pass ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
"""
    p = d / f"job_{a.tag}.sh"
elif a.c == "aux":
    body = HEAD + f"""# LV-05 auxiliary checks on the trace job's artifacts and one more execution-path switch.
# (1) rounding-only engine against real FP8 storage, score float for score float and selection for selection (lv05_rndcheck.py, numpy, from the trace job's files);
# (2) the four named tasks with BASALT_QWEN4_PROMPT_WHOLE=1 (the whole prompt in one pass instead of chunks), FP32 and FP8 on the lv05dbg engine.
# Verdict: pass when (1) produced its summary and every (2) run is complete and carries its own banner (lv05_trace_grade.py); the equality counts are the measurement.
DBG={a.dbg}
chk $DBG {a.dbgsha}
B=$L/aux; rm -rf $B; mkdir -p $B
$PY312 $L/tools/lv05_rndcheck.py $L/trace --out $B/rndcheck.json > $B/rndcheck.txt 2>&1; rc1=$?
W=/root/integ/ink/work/work-qwen4.jsonl.gz
BASALT_QWEN4_PROMPT_WHOLE=1 $SERVE_PY/bin/python3 $L/tools/lv05_trace_run.py --engine $DBG --serve-py $SERVE_PY --pack $KVP --work $W --out $B/pw --tasks {NAMED} --arm fp32= --arm fp8=--indexer-fp8 --windows 64 > $B/pw.log 2>&1 || true
V=$($SERVE_PY/bin/python3 $L/tools/lv05_trace_grade.py $B/pw --plan fp32:{NAMED}:1:1 --plan fp8:{NAMED}:1:1 --out $B/grade-pw.json 2>$B/grade.err)
if [ $rc1 = 0 ] && [ -s $B/rndcheck.json ] && [ "$V" = pass ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
"""
    p = d / f"job_{a.tag}.sh"
else:
    body = HEAD + f"""# LV-05 BF16-referenced check at long context: basalt-bench --quality against the stored BF16 reference (assistant rows, #2139's settings but --quality-max-context 34000
# so the corpus's seven conversations of 8.5K to 32K tokens run) for FP32 and --indexer-fp8 on the same engine.  Same estimator for both arms; no comparison with
# other estimators.  Verdict: pass when both arms produced a result with the quality block ran=true.
E={a.engine}
chk $E {a.sha}
Q=/var/lib/foxfire/quality/qwen4-35b-a3b
( cd $Q && sha256sum -c SHA256SUMS ) || {{ echo "reference hash" >&2; exit 2; }}
B=$L/qref34k; rm -rf $B; mkdir -p $B
for arm in fp32 fp8; do
  X=""; [ $arm = fp8 ] && X="--indexer-fp8"
  mkdir -p $B/$arm/home
  HOME=$B/$arm/home $E/bin/basalt-bench --model $KVP --quality $Q/ref_qwen4_35b_assistant.safetensors --quality-role assistant --quality-max-context 34000 \\
    --quality-boot 2000 --logs $B/$arm/logs -o json -- --kv nvfp4 --spec 0 --max-context 34000 $X > $B/$arm/result.json 2> $B/$arm/stderr || true
done
$SERVE_PY/bin/python3 - <<'PY' > $GPUQ_JOB_DIR/verdict
import json
B = "{'/var/lib/foxfire/leviathan/lv05/qref34k'}"
try:
    ok = all(json.load(open(f"{{B}}/{{a}}/result.json"))["quality"]["ran"] for a in ("fp32", "fp8"))
except Exception:
    ok = False
print("pass" if ok else "fail")
PY
exit 0
"""
    p = d / f"job_{a.tag}.sh"
p.write_text(body)
print(p)
