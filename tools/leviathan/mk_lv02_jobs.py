#!/usr/bin/env python3
"""LV-02: write the FEAT-001 gpuq jobs for one lv02 engine (hash-checked): equality+overhead (control vs lv02 stats off vs on), the window profile (185-task corpus at
six workers with stats on, then spec_probe2 at concurrency 1,2,4,6 with stats on), and the Nsight Compute sample.
  mk_lv02_jobs.py --engine /nix/store/...-basalt-qwen4-lv02-0.7.2 --binsha HEX [--tag lv02a]
Control = AS-06 arm F (basalt-as06-f) with the balanced environment (arm Fbal of job_a06_common.sh). Every verdict is computed from measured fields:
lv02_stats.py equal / check on the files the run wrote, pass.json counts, probe cells. Jobs write verdict.why."""
import argparse, pathlib
ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--binsha", required=True); ap.add_argument("--tag", default="lv02a")
ap.add_argument("--ncu", default="/nix/store/06y381q4rmrzsabv41h1f1ryx79z7g6x-cuda13.4-nsight_compute-2026.3.1.2/bin/ncu")
a = ap.parse_args()
PRE = f'''. /var/lib/foxfire/aftershock/jobs/a06/job_a06_common.sh
LV={a.engine}
chk $LV {a.binsha}
export $(arm_env Fbal)
L=/var/lib/foxfire/leviathan/lv02; mkdir -p $L; cp /var/lib/foxfire/leviathan/lv02_stats.py $L/ 2>/dev/null
ST=$SERVE_PY/bin/python3; TOOL=/var/lib/foxfire/leviathan/lv02_stats.py
SP=/var/lib/foxfire/overclock/spec_probe2.py
probe() {{ # TAG ENGINE STATS_FILE_OR_EMPTY
  ( [ -n "$3" ] && export BASALT_QWEN4_LV02_STATS=$3; $ST $SP --engine $2 --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $D/$1 --modes dflash8 \\
      --kinds text,code,reasoning,json,tool --conc 1,2,4,6 --nreq 8 ) || true
}}
'''
EQ = PRE + f'''D=$L/{a.tag}-eq; rm -rf $D; mkdir -p $D; J=$GPUQ_JOB_DIR
for r in 1 2; do probe ctl$r $E_F ""; probe off$r $LV ""; probe on$r $LV $D/stats-on$r.jsonl; done
{{
ok=1; chkl() {{ "$@" && echo "ok: $*" || {{ echo "FAIL: $*"; ok=0; }}; }}
for t in ctl1 off1 on1 ctl2 off2 on2; do [ -s $D/$t/probe.json ] || {{ echo "FAIL: no probe $t"; ok=0; }}; done
chkl $ST $TOOL equal $D/ctl1/probe.json $D/off1/probe.json $D/on1/probe.json $D/ctl2/probe.json $D/off2/probe.json $D/on2/probe.json
[ -e $D/off1/stats.jsonl ] && {{ echo "FAIL: stats written with the env unset"; ok=0; }}
ls $D/*.jsonl 2>/dev/null | grep -qv stats-on && {{ echo "FAIL: a stats file from an unset run"; ok=0; }}
for r in 1 2; do chkl $ST $TOOL check $D/stats-on$r.jsonl --min-windows 300 --min-engine-frac 0.9 --min-conc 1 2 4 6; done
$ST $TOOL summarize $D/stats-on1.jsonl $D/stats-on2.jsonl --json $D/summary.json > $D/summary.txt 2>&1 || ok=0
for r in 1 2; do $ST $TOOL overhead --off $D/off$r/probe.json --on $D/on$r/probe.json --json $D/overhead-off-on$r.json > /dev/null 2>&1 || {{ echo "FAIL: overhead $r"; ok=0; }}; done
$ST $TOOL overhead --off $D/ctl1/probe.json --on $D/off1/probe.json --json $D/overhead-ctl-off1.json > /dev/null 2>&1 || ok=0
for t in ctl1 off1 on1; do echo "graph lines $t:"; cat $D/$t/home/.cache/basalt/*/engine.log 2>/dev/null | grep -i "graph" | grep -i "node" | sed 's/[0-9.]*ms//g' | sort | uniq -c | head -5; done
echo ok=$ok
}} > $J/verdict.why 2>&1
grep -q "^ok=1" $J/verdict.why && echo pass > $J/verdict || echo fail > $J/verdict
exit 0
'''
PROF = PRE + f'''D=$L/{a.tag}-profile; rm -rf $D; mkdir -p $D; J=$GPUQ_JOB_DIR
R0D=/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt
. /root/integ/tools/integrated/env.sh
( export BASALT_QWEN4_LV02_STATS=$D/stats-corpus.jsonl; cd /root/integ
  $PY /root/integ/tools/integrated/inkcmp/inkbench_d.py --arm lv02-prof-D8 --out $D/corpus --work /root/integ/ink/work/work-qwen4.jsonl.gz --plan /root/integ/ink/work/plan.json \\
    --passes 6:full --boot-engine $LV --pack $KVP --spec 8 --drafter dflash2 ) || true
sha256sum $LV/bin/basalt > $D/engine.sha256; sha256sum $KVP > $D/pack.sha256
probe prof $LV $D/stats-probe.jsonl
{{
ok=1; chkl() {{ "$@" && echo "ok: $*" || {{ echo "FAIL: $*"; ok=0; }}; }}
$ST - <<PY || ok=0
import json, sys
p = json.load(open("$D/corpus/L6-full/pass.json"))
good = p["n_requests"] == 185 and p["n_ok"] == 185 and p["n_failed"] == 0 and p["n_timed_out"] == 0
print(("ok: " if good else "FAIL: ") + f"corpus {{p['n_ok']}}/{{p['n_requests']}} ok, {{p['n_failed']}} failed, wall {{p['wall_s']:.1f}} s")
sys.exit(0 if good else 1)
PY
chkl $ST $TOOL check $D/stats-corpus.jsonl --min-windows 4000 --min-engine-frac 0.9 --min-conc 5 6
chkl $ST $TOOL check $D/stats-probe.jsonl --min-windows 300 --min-engine-frac 0.9 --min-conc 1 2 4 6
$ST $TOOL summarize $D/stats-corpus.jsonl --json $D/summary-corpus.json > $D/summary-corpus.txt 2>&1 || ok=0
$ST $TOOL summarize $D/stats-probe.jsonl --json $D/summary-probe.json > $D/summary-probe.txt 2>&1 || ok=0
echo ok=$ok
}} > $J/verdict.why 2>&1
grep -q "^ok=1" $J/verdict.why && echo pass > $J/verdict || echo fail > $J/verdict
exit 0
'''
NCU = PRE + f'''D=$L/{a.tag}-ncu; rm -rf $D; mkdir -p $D; J=$GPUQ_JOB_DIR
$ST /var/lib/foxfire/leviathan/lv02_ncu.py --engine $LV --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $D --ncu {a.ncu} --conc 6 || true
{{
ok=1
$ST - <<PY || ok=0
import json, sys
s = json.load(open("$D/summary.json"))
k = s.get("kernels", {{}})
good = s.get("loaded") and s.get("profiled_launches", 0) >= 50 and any("native" in n or "grouped" in n for n in k) and all(0 <= v["l2_hit_pct_mean"] <= 100 and v["dram_mb_mean"] >= 0 for v in k.values())
print(("ok: " if good else "FAIL: ") + f"loaded={{s.get('loaded')}} profiled={{s.get('profiled_launches')}} kernels={{list(k)[:6]}}")
sys.exit(0 if good else 1)
PY
echo ok=$ok
}} > $J/verdict.why 2>&1
grep -q "^ok=1" $J/verdict.why && echo pass > $J/verdict || echo fail > $J/verdict
exit 0
'''
d = pathlib.Path(__file__).resolve().parent / "jobs"; d.mkdir(exist_ok=True)
for n, b in (("eq", EQ), ("profile", PROF), ("ncu", NCU)):
    p = d / f"job_{a.tag}_{n}.sh"; p.write_text(b); print(p)
