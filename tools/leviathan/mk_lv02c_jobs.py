#!/usr/bin/env python3
"""LV-02C: write the gpuq job of the expert-kernel comparison.
  mk_lv02c_jobs.py --engine /nix/store/...-basalt-qwen4-lv02-0.7.2 --binsha HEX --tests /nix/store/...-basalt-qwen4-lv02-tests-0.7.2 --benchsha HEX [--tag lv02c]
One job (bench): (1) lv02_expert_bench on sampled plans (measured union table), (2) the lv02 engine on synthetic spec_probe2 prompts (five kinds, concurrency
1,2,4,6) with BASALT_QWEN4_LV02_CAP writing the FFN inputs and routed ids of five layers to the job directory, (3) lv02_expert_bench on those captured plans.
Verdict `pass` = the experiment is valid (lv02c_verdict.py report: every geometry has the control and every candidate, finite positive numbers, a sane control
error against the FP64 reference, repeatable candidates; capstat: enough windows in enough row classes); the integrate / reject decision is printed to
verdict.why and decision.json, from measured times and errors only.  Both binaries are checked by sha256 before anything runs."""
import argparse, pathlib
ap = argparse.ArgumentParser()
ap.add_argument("--engine", default=""); ap.add_argument("--binsha", default="")
ap.add_argument("--tests", required=True); ap.add_argument("--benchsha", required=True)
ap.add_argument("--tag", default="lv02c"); ap.add_argument("--profile-dir", default="/var/lib/foxfire/leviathan/lv02/lv02a-profile")
ap.add_argument("--reuse-cap", default="", help="captured plans of an earlier job (read only): the engine is not run, no engine hash is needed")
ap.add_argument("--rows", default="", help="comma list of rows for the synthetic sweep (default: the bench's)")
ap.add_argument("--out", default=str(pathlib.Path(__file__).parent / "jobs" / "job_lv02c_bench.sh"))
a = ap.parse_args()
rows = f"--rows {a.rows}" if a.rows else ""
nrows = len(a.rows.split(",")) if a.rows else 10
JOB = f'''. /var/lib/foxfire/aftershock/jobs/a06/job_a06_common.sh
LV={a.engine}
chk $LV {a.binsha}
BN={a.tests}/bin/lv02_expert_bench
[ "$(sha256sum $BN | cut -d" " -f1)" = {a.benchsha} ] || {{ echo "hash $BN" >&2; exit 2; }}
export $(arm_env Fbal)
L=/var/lib/foxfire/leviathan/lv02; mkdir -p $L
ST=$SERVE_PY/bin/python3; VT=/var/lib/foxfire/leviathan/lv02c_verdict.py
SP=/var/lib/foxfire/overclock/spec_probe2.py
PD={a.profile_dir}
D=$L/{a.tag}-bench; rm -rf $D; mkdir -p $D/cap; J=$GPUQ_JOB_DIR
sha256sum $LV/bin/basalt $BN $VT > $D/shas.txt
# 1: the kernels on sampled plans (the measured multiplicity law), synthetic activations
$BN --json $D/bench-synth.jsonl {rows} > $D/bench-synth.txt 2>&1; echo $? > $D/rc-synth
# 2: the engine's own FFN inputs and routed ids, synthetic prompts only; every 12th window of five layers, kept on this host
( export BASALT_QWEN4_LV02_CAP=$D/cap BASALT_QWEN4_LV02_CAP_EVERY=12 BASALT_QWEN4_LV02_CAP_MAX=600
  $ST $SP --engine $LV --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $D/probe --modes dflash8 \\
    --kinds text,code,reasoning,json,tool --conc 1,2,4,6 --nreq 8 ) || true
# 3: the kernels on the captured plans and rows
$BN --cap $D/cap --json $D/bench-cap.jsonl > $D/bench-cap.txt 2>&1; echo $? > $D/rc-cap
{{
ok=1; chkl() {{ "$@" && echo "ok: $*" || {{ echo "FAIL: $*"; ok=0; }}; }}
[ "$(cat $D/rc-synth)" = 0 ] && echo "ok: synthetic sweep exit 0" || {{ echo "FAIL: synthetic sweep exit $(cat $D/rc-synth)"; ok=0; }}
[ "$(cat $D/rc-cap)" = 0 ] && echo "ok: captured sweep exit 0" || {{ echo "FAIL: captured sweep exit $(cat $D/rc-cap)"; ok=0; }}
n=$(grep -c '"kernel":"control_dp4a"' $D/bench-synth.jsonl); [ "$n" = {nrows} ] && echo "ok: $n synthetic geometries" || {{ echo "FAIL: $n synthetic geometries, expected {nrows}"; ok=0; }}
chkl $ST $VT capstat $D/cap --min-records 60 --min-classes 6
echo "== synthetic plans"; $ST $VT report $D/bench-synth.jsonl --mix $PD/stats-corpus.jsonl --out $D/rep-synth > $D/rep-synth.txt || ok=0; tail -3 $D/rep-synth.txt
echo "== captured plans";  $ST $VT report $D/bench-cap.jsonl --mix $PD/stats-corpus.jsonl --out $D/rep-cap > $D/rep-cap.txt || ok=0; tail -3 $D/rep-cap.txt
echo ok=$ok
}} > $J/verdict.why 2>&1
grep -q "^ok=1" $J/verdict.why && echo pass > $J/verdict || echo fail > $J/verdict
exit 0
'''
if a.reuse_cap:
    JOB = f'''. /var/lib/foxfire/aftershock/jobs/a06/job_a06_common.sh
BN={a.tests}/bin/lv02_expert_bench
[ "$(sha256sum $BN | cut -d" " -f1)" = {a.benchsha} ] || {{ echo "hash $BN" >&2; exit 2; }}
L=/var/lib/foxfire/leviathan/lv02; mkdir -p $L
ST=$SERVE_PY/bin/python3; VT=/var/lib/foxfire/leviathan/lv02c_verdict.py
PD={a.profile_dir}
CAP={a.reuse_cap}
D=$L/{a.tag}-bench; rm -rf $D; mkdir -p $D; J=$GPUQ_JOB_DIR
sha256sum $BN $VT > $D/shas.txt
for r in 1 2; do   # two repeats of each sweep: the spread between them is the noise of the comparison
  $BN --json $D/bench-synth-$r.jsonl {rows} > $D/bench-synth-$r.txt 2>&1; echo $? > $D/rc-synth-$r
  $BN --cap $CAP --json $D/bench-cap-$r.jsonl > $D/bench-cap-$r.txt 2>&1; echo $? > $D/rc-cap-$r
done
{{
ok=1; chkl() {{ "$@" && echo "ok: $*" || {{ echo "FAIL: $*"; ok=0; }}; }}
for r in 1 2; do
  [ "$(cat $D/rc-synth-$r)" = 0 ] && echo "ok: synthetic sweep $r exit 0" || {{ echo "FAIL: synthetic sweep $r exit $(cat $D/rc-synth-$r)"; ok=0; }}
  [ "$(cat $D/rc-cap-$r)" = 0 ] && echo "ok: captured sweep $r exit 0" || {{ echo "FAIL: captured sweep $r exit $(cat $D/rc-cap-$r)"; ok=0; }}
  n=$(grep -c '"kernel":"control_tile"' $D/bench-synth-$r.jsonl); [ "$n" = {nrows} ] && echo "ok: $n synthetic geometries (repeat $r)" || {{ echo "FAIL: $n synthetic geometries, expected {nrows}"; ok=0; }}
done
chkl $ST $VT capstat $CAP --min-records 60 --min-classes 6
for r in 1 2; do
  echo "== synthetic plans, repeat $r"; $ST $VT report $D/bench-synth-$r.jsonl --mix $PD/stats-corpus.jsonl --out $D/rep-synth-$r > $D/rep-synth-$r.txt || ok=0; tail -2 $D/rep-synth-$r.txt
  echo "== captured plans, repeat $r";  $ST $VT report $D/bench-cap-$r.jsonl --mix $PD/stats-corpus.jsonl --out $D/rep-cap-$r > $D/rep-cap-$r.txt || ok=0; tail -2 $D/rep-cap-$r.txt
done
echo ok=$ok
}} > $J/verdict.why 2>&1
grep -q "^ok=1" $J/verdict.why && echo pass > $J/verdict || echo fail > $J/verdict
exit 0
'''
pathlib.Path(a.out).write_text(JOB)
print(a.out)
# the smoke job: the bench alone on a short sweep (one narrow and two wide geometries, four layers), to find a harness or kernel defect before the full job
SMOKE = f'''. /var/lib/foxfire/aftershock/jobs/a06/job_a06_common.sh
BN={a.tests}/bin/lv02_expert_bench
[ "$(sha256sum $BN | cut -d" " -f1)" = {a.benchsha} ] || {{ echo "hash $BN" >&2; exit 2; }}
L=/var/lib/foxfire/leviathan/lv02; mkdir -p $L
ST=$SERVE_PY/bin/python3; VT=/var/lib/foxfire/leviathan/lv02c_verdict.py
D=$L/{a.tag}-smoke; rm -rf $D; mkdir -p $D; J=$GPUQ_JOB_DIR
sha256sum $BN $VT > $D/shas.txt
$BN --quick --json $D/bench.jsonl > $D/bench.txt 2>&1; echo $? > $D/rc
{{
ok=1
[ "$(cat $D/rc)" = 0 ] && echo "ok: bench exit 0" || {{ echo "FAIL: bench exit $(cat $D/rc)"; ok=0; }}
$ST $VT report $D/bench.jsonl --out $D/rep || ok=0
echo ok=$ok
}} > $J/verdict.why 2>&1
grep -q "^ok=1" $J/verdict.why && echo pass > $J/verdict || echo fail > $J/verdict
exit 0
'''
pathlib.Path(a.out).with_name("job_lv02c_smoke.sh").write_text(SMOKE)
