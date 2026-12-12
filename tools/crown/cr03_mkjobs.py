#!/usr/bin/env python3
"""CROWN CR-03: write the gpuq job scripts of the indexer-representation screen (tools/crown/jobs/job_<tag>.sh) from the one arm table
(cr03_arms.py).  The tools run from /var/lib/foxfire/crown/idx/tools on esnixi (cr03_ship.sh copies them there).
  stage0 --tag T --dbg STORE --dbgsha HEX [--arms a,b,...] [--fp32-layers 8,7,9] [--repeat N]
      the four named L6 tasks traced on the crown-idx-dbg engine, one fresh server per (arm, task): QSA selection trace + block-score trace;
      cr03_selmatch.py compare writes per-arm overlap / score error / per-layer divergence vs fp32, grade checks each run's own banner tokens;
      with --repeat N > 1 every rep k is compared with fp32's rep k, and fp32's reps 1.. with its rep 0 (the FP32-vs-FP32 noise floor)
  stage1 --tag T --engine STORE --sha HEX --arms a,b,... [--fp32-layers 1,2,3] [--ctxs 32768:80:25500,...] [--seed-start 2000]
      reasoning-enabled retrieval (lv05_ctxprobe.py run, one server a (context, arm)), analyzed by cr03_ctxanalyze.py
Each job refuses to run when an engine binary's sha256 differs and writes `pass` to $GPUQ_JOB_DIR/verdict only when the harness ran and its own
evidence checks out (the selftests, every arm's banner tokens, every slot graded); the retrieval counts are the measurement and never decide it."""
import argparse, pathlib, sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cr03_arms as arms
NAMED = "needle-32-001,toolcall-128-017,toolcall-32-098,toolcall-32-030"
CTXS = "32768:80:25500,131072:60:123500,262144:30:250000"
ALL_ARMS = ["fp32", "e4m3", "e4m3r", "e4m3g2", "e4m3g4", "e4m3g8", "i8r", "i8g4", "f16", "bf16", "selective"]
HEAD = """. /var/lib/foxfire/nw01/scripts/env_nw01.sh
chk() { [ "$(sha256sum $1/bin/basalt | cut -d" " -f1)" = $2 ] || { echo "hash $1" >&2; exit 2; }; }
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
CR=/var/lib/foxfire/crown/idx
T=$CR/tools
PY312=/nix/store/4dr4iyc0j48m4f899afvjrdg39fld7sp-python3-3.12.16-env/bin/python3
# the probes start their servers in new sessions; on any exit or stop of this job, kill every process that carries this job's GPUQ_JOB
reap() { for f in /proc/[0-9]*/environ; do p=${f#/proc/}; p=${p%/environ}; [ "$p" = $$ ] && continue
  tr '\\0' '\\n' < $f 2>/dev/null | grep -qx "GPUQ_JOB=$GPUQ_JOB" && kill -KILL $p 2>/dev/null; done; }
trap 'reap; exit 143' TERM INT
trap reap EXIT
"""
ENV = """export BASALT_QWEN4_PROMPT_WHOLE=1
export BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
"""
def arm_list(spec, layers):
    out = []
    for n in spec.split(","):
        if n not in ALL_ARMS:
            raise SystemExit(f"unknown arm {n}: {ALL_ARMS}")
        if n == "selective" and not layers:
            raise SystemExit("the selective arm needs --fp32-layers (the three layers of the Stage 0 FP8 divergence ranking)")
        out.append(n)
    if "fp32" not in out:
        raise SystemExit("every job carries the fp32 arm: the pairing reference")
    return out
def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="c", required=True)
    s0 = sub.add_parser("stage0"); s0.add_argument("--tag", required=True); s0.add_argument("--dbg", required=True); s0.add_argument("--dbgsha", required=True)
    s0.add_argument("--arms", default="fp32,e4m3,e4m3r,e4m3g2,e4m3g4,e4m3g8,i8r,i8g4,f16,bf16"); s0.add_argument("--tasks", default=NAMED)
    s0.add_argument("--fp32-layers", default=""); s0.add_argument("--repeat", type=int, default=1)
    s1 = sub.add_parser("stage1"); s1.add_argument("--tag", required=True); s1.add_argument("--engine", required=True); s1.add_argument("--sha", required=True)
    s1.add_argument("--arms", required=True); s1.add_argument("--fp32-layers", default=""); s1.add_argument("--ctxs", default=CTXS); s1.add_argument("--decoys", default="4")
    s1.add_argument("--max-tokens", default="6000"); s1.add_argument("--seed-start", default="2000"); s1.add_argument("--reasoning", default="low")
    a = ap.parse_args()
    d = HERE / "jobs"; d.mkdir(exist_ok=True)
    if a.c == "stage0":
        layers = [int(x) for x in a.fp32_layers.split(",")] if a.fp32_layers else []
        names = arm_list(a.arms, layers)
        armopts = " ".join(f"--arm '{n}={arms.flags(n, layers)}'" for n in names)
        garms = ",".join(n + (":" + ",".join(map(str, layers)) if n == "selective" else "") for n in names)
        lay = ",".join(map(str, layers))
        cmps = ""
        for k in range(a.repeat):
            cmps += (f"$PY312 $T/cr03_selmatch.py compare $B/named $TASKARGS --arms {','.join(names)} --ref fp32 --rep {k} --rank-arm e4m3 --out $B/stage0_rep{k}.json "
                     f">> $B/compare.txt 2>&1 || cmp=1\n")
            if k > 0:
                cmps += (f"$PY312 $T/cr03_selmatch.py compare $B/named $TASKARGS --arms fp32 --ref fp32 --rep {k} --ref-rep 0 --out $B/floor_rep{k}.json "
                         f">> $B/compare.txt 2>&1 || cmp=1\n")
        body = HEAD + f"""# CROWN CR-03 Stage 0: the four named L6 tasks ({a.tasks}) traced on the crown-idx-dbg engine for arms {','.join(names)}: one fresh server per (arm, task) with
# BASALT_QWEN4_QSA_TRACE (selections) and BASALT_QWEN4_QSA_SCORE_TRACE (the scorers' own block scores, dequantized whatever the key format) on.
# cr03_selmatch.py compare: per arm vs fp32 the selection overlap, near-cutoff flips, score error, and per layer the divergence ranking (the three layers of
# the selective-FP32 arm).  Verdict: pass when every planned run is complete and carries its arm's own banner tokens and the engine's trace magic
# (cr03_selmatch.py grade) and the comparison was written; the overlaps are the measurement.
export BASALT_QWEN4_PROMPT_WHOLE=1
DBG={a.dbg}
chk $DBG {a.dbgsha}
B=$CR/stage0/{a.tag}; rm -rf $B; mkdir -p $B
W=/root/integ/ink/work/work-qwen4.jsonl.gz
$PY312 $T/cr03_selmatch.py selftest > $B/selftest.txt 2>&1; st=$?
$SERVE_PY/bin/python3 $T/lv05_trace_run.py --engine $DBG --serve-py $SERVE_PY --pack $KVP --work $W --out $B/named --tasks {a.tasks} {armopts} --repeat {a.repeat} --windows 64 > $B/named.log 2>&1 || true
TASKARGS=$(for t in $(echo {a.tasks} | tr , ' '); do printf -- "--task %s " $t; done)
cmp=0
{cmps}cp $B/stage0_rep0.json $B/stage0.json 2>/dev/null
V=$($PY312 $T/cr03_selmatch.py grade $B/named --arms {garms} --tasks {a.tasks} --reps {a.repeat} --out $B/grade.json 2>$B/grade.err)
cp $B/stage0*.json $B/floor*.json $B/grade.json $GPUQ_JOB_DIR/ 2>/dev/null
if [ $st = 0 ] && [ $cmp = 0 ] && [ -s $B/stage0.json ] && [ "$V" = pass ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
"""
        p = d / f"job_{a.tag}.sh"
    else:
        layers = [int(x) for x in a.fp32_layers.split(",")] if a.fp32_layers else []
        names = arm_list(a.arms, layers)
        armopts = " ".join(f"--arm '{n}={arms.flags(n, layers)}'" for n in names)
        runs = ""
        for item in a.ctxs.split(","):
            ctx, seeds, *rest = item.split(":")
            tgt = f" --target {rest[0]}" if rest else ""
            runs += (f"$SERVE_PY/bin/python3 $T/lv05_ctxprobe.py run --engine $E --serve-py $SERVE_PY --pack $KVP --out $B/{ctx} --ctx {ctx} --seeds {seeds}{tgt} "
                     f"--decoys {a.decoys} {armopts} --reasoning {a.reasoning} --max-tokens {a.max_tokens} --seed-start {a.seed_start} > $B/{ctx}.log 2>&1 || true\n")
        lay = f" --fp32-layers {a.fp32_layers}" if a.fp32_layers else ""
        body = HEAD + f"""# CROWN CR-03 Stage 1: reasoning-enabled retrieval with near-duplicate decoys (lv05_ctxprobe.py, three graded slots a prompt) on the crown-idx engine for arms
# {','.join(names)}; contexts {a.ctxs} (ctx:prompts:target tokens), reasoning {a.reasoning}, max tokens {a.max_tokens}, seed start {a.seed_start} (LV-05 ctx_think3's prompts), the FP8-class
# arms at the original selection budget (no BASALT_QSA_FP8_BUDGET_MULT).  One server a (context, arm), the same prompts for every arm.
# cr03_ctxanalyze.py: per arm the paired slot table against fp32 and against e4m3, exact McNemar, prompt-level McNemar, Wilson 95%.
# Verdict: pass when the graders' selftests pass and the analysis finds every arm's own startup-line tokens, its flags in the recorded command, the same seeds
# for every arm and every slot graded (harness_ok); the retrieval counts are the measurement and never decide it.
{ENV}E={a.engine}
chk $E {a.sha}
B=$CR/stage1/{a.tag}; rm -rf $B; mkdir -p $B
$SERVE_PY/bin/python3 $T/lv05_ctxprobe.py selftest > $B/selftest.txt 2>&1; st=$?
$SERVE_PY/bin/python3 $T/cr03_ctxanalyze.py selftest >> $B/selftest.txt 2>&1; st2=$?
{runs}$SERVE_PY/bin/python3 $T/cr03_ctxanalyze.py analyze $B --out $B/analysis.json{lay} > $B/analyze.txt 2>&1; an=$?
cp $B/analysis.json $GPUQ_JOB_DIR/ 2>/dev/null
if [ $st = 0 ] && [ $st2 = 0 ] && [ $an = 0 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
"""
        p = d / f"job_{a.tag}.sh"
    p.write_text(body)
    print(p)
if __name__ == "__main__":
    main()
