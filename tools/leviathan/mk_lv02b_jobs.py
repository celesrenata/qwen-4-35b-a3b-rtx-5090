#!/usr/bin/env python3
"""LV-02 FEAT-002: write the gpuq jobs for the adaptive-depth arms on one lv02 engine (hash-checked).
  mk_lv02b_jobs.py --engine /nix/store/...-basalt-qwen4-lv02-0.7.2 --binsha HEX [--tag lv02b] [--profile-dir /var/lib/foxfire/leviathan/lv02/lv02a-profile]
Jobs (submit all after the lv02a-profile job, whose stats give the measured union table: lv02_stats.py union-table):
  eq     A1 (BASALT_QWEN4_LV02_ADAPT=1 + union table) and C1 against control: spec_probe2 greedy hashes equal per kind at concurrency 1 and, with --eq-conc,
         for fixed prompts sent 2, 4 and 6 at a time (graded where two control runs agree; lv02_stats.py equal-conc)
  screen arms C0a, C1, S4 (--spec 4), S6 (--spec 6), A1, C0b on the same engine, stats on, spec_probe2 conc 1,2,4,6; lv02_stats.py arms -> arms.json, winner.txt
  corpus after screen: 185-task corpus at six workers, 3 repeats of control and of the screen's winner (none when there is no winner: the job then writes verdict `skipped`, a non-pass state that gpuq reads as unsuccessful, and verdict.why starts with SKIPPED)
Verdicts come from measured fields (lv02_stats.py equal/check/arms, pass.json counts), never unconditionally."""
import argparse, pathlib
ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--binsha", required=True); ap.add_argument("--tag", default="lv02b")
ap.add_argument("--profile-dir", default="/var/lib/foxfire/leviathan/lv02/lv02a-profile")
ap.add_argument("--force-winner", default="", help="corpus job runs this arm (C1,S4,S6,A1) instead of the screen's winner; it then needs no screen job")
ap.add_argument("--cap-eq", action="store_true", help="eq job adds an arm with BASALT_QWEN4_LV02_CAP set (capture must not change greedy hashes)")
a = ap.parse_args()
PRE = f'''. /var/lib/foxfire/aftershock/jobs/a06/job_a06_common.sh
LV={a.engine}
chk $LV {a.binsha}
export $(arm_env Fbal)
L=/var/lib/foxfire/leviathan/lv02; mkdir -p $L; cp /var/lib/foxfire/leviathan/lv02_stats.py $L/ 2>/dev/null
ST=$SERVE_PY/bin/python3; TOOL=/var/lib/foxfire/leviathan/lv02_stats.py
SP=/var/lib/foxfire/overclock/spec_probe2.py
PD={a.profile_dir}
D=$L/{a.tag}-@N@; rm -rf $D; mkdir -p $D; J=$GPUQ_JOB_DIR
# the measured union table (rows -> distinct experts a layer) of the profile job's own windows
$ST $TOOL union-table $PD/stats-corpus.jsonl $PD/stats-probe.jsonl --out $D/union.txt > /dev/null 2>&1 || true
UN=$D/union.txt
probe() {{ # TAG ENGINE MODE STATS_FILE_OR_EMPTY [ENV=VAL ...]
  ( t=$1; e=$2; m=$3; s=$4; shift 4; for kv in "$@"; do export "$kv"; done
    [ -n "$s" ] && export BASALT_QWEN4_LV02_STATS=$s
    $ST $SP --engine $e --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $D/$t --modes $m \\
      --kinds text,code,reasoning,json,tool --conc 1,2,4,6 --nreq 8 $EQC ) || true
}}
'''
EQ = PRE.replace("@N@", "eq") + '''EQC=--eq-conc=2,4,6
for r in 1 2; do
  probe ctl$r $E_F dflash8 ""
  probe a1_$r $LV dflash8 $D/stats-a1_$r.jsonl BASALT_QWEN4_LV02_ADAPT=1 BASALT_QWEN4_LV02_ADAPT_UNION=$UN
  probe c1_$r $LV dflash8 "" BASALT_EXP_DRAFT_COST=1
@CAPRUN@done
{
ok=1; chkl() { "$@" && echo "ok: $*" || { echo "FAIL: $*"; ok=0; }; }
[ -s $UN ] && echo "ok: union table $(wc -l < $UN) points" || { echo "FAIL: no union table from $PD"; ok=0; }
for t in ctl1 a1_1 c1_1 ctl2 a1_2 c1_2; do [ -s $D/$t/probe.json ] || { echo "FAIL: no probe $t"; ok=0; }; done
chkl $ST $TOOL equal $D/ctl1/probe.json $D/a1_1/probe.json $D/ctl2/probe.json $D/a1_2/probe.json
chkl $ST $TOOL equal $D/ctl1/probe.json $D/c1_1/probe.json $D/c1_2/probe.json
@CAPCHK@# concurrency 2,4,6: fixed prompts sent together, graded where the control repeats agree
chkl $ST $TOOL equal-conc --ctl $D/ctl1/probe.json $D/ctl2/probe.json --arm $D/a1_1/probe.json $D/a1_2/probe.json
chkl $ST $TOOL equal-conc --ctl $D/ctl1/probe.json $D/ctl2/probe.json --arm $D/c1_1/probe.json $D/c1_2/probe.json
for r in 1 2; do chkl $ST $TOOL check $D/stats-a1_$r.jsonl --min-windows 300 --min-engine-frac 0.9 --min-conc 1 2 4 6; done
echo ok=$ok
} > $J/verdict.why 2>&1
grep -q "^ok=1" $J/verdict.why && echo pass > $J/verdict || echo fail > $J/verdict
exit 0
'''
SCREEN = PRE.replace("@N@", "screen") + '''probe C0a $LV dflash8 $D/stats-C0a.jsonl
probe C1 $LV dflash8 $D/stats-C1.jsonl BASALT_EXP_DRAFT_COST=1
probe S4 $LV dflash4 $D/stats-S4.jsonl
probe S6 $LV dflash6 $D/stats-S6.jsonl
probe A1 $LV dflash8 $D/stats-A1.jsonl BASALT_QWEN4_LV02_ADAPT=1 BASALT_QWEN4_LV02_ADAPT_UNION=$UN
probe C0b $LV dflash8 $D/stats-C0b.jsonl
{
ok=1
[ -s $UN ] && echo "ok: union table $(wc -l < $UN) points" || { echo "FAIL: no union table"; ok=0; }
for t in C0a C1 S4 S6 A1 C0b; do [ -s $D/$t/probe.json ] || { echo "FAIL: no probe $t"; ok=0; }; done
$ST $TOOL arms C0a=$D/stats-C0a.jsonl C1=$D/stats-C1.jsonl S4=$D/stats-S4.jsonl S6=$D/stats-S6.jsonl A1=$D/stats-A1.jsonl C0b=$D/stats-C0b.jsonl \\
   --control C0a C0b --min-windows 200 --conc 1 2 4 6 --json $D/arms.json > $D/arms.txt 2>&1 && echo "ok: arms table valid" || { echo "FAIL: arms table"; ok=0; }
$ST - > $D/winner.txt <<PY || ok=0
import json
print(json.load(open("$D/arms.json"))["winner"] or "none")
PY
echo "winner: $(cat $D/winner.txt)"
$ST - <<PY || ok=0
import json
for t in ("C0a", "C1", "S4", "S6", "A1", "C0b"):
    m = next(iter(json.load(open(f"$D/{t}/probe.json"))["modes"].values()))
    cells = [c["aggregate_tok_s"] for c in m["cells"] if "aggregate_tok_s" in c]
    print(f"tok/s {t}: mean of {len(cells)} cells {sum(cells) / max(1, len(cells)):.1f}")
PY
echo ok=$ok
} > $J/verdict.why 2>&1
grep -q "^ok=1" $J/verdict.why && echo pass > $J/verdict || echo fail > $J/verdict
exit 0
'''
CORPUS = PRE.replace("@N@", "corpus") + '''SD=$L/@TAG@-screen
W=@WSRC@
if [ -z "$W" ]; then echo "FAIL: no winner.txt from the screen job" > $J/verdict.why; echo fail > $J/verdict; exit 0; fi
if [ "$W" = none ]; then echo "SKIPPED: the screen found no arm beyond noise, nothing was run (no measurement)" > $J/verdict.why; echo skipped > $J/verdict; exit 0; fi
. /root/integ/tools/integrated/env.sh
corpus() { # TAG ENGINE SPEC [ENV=VAL ...]
  ( t=$1; e=$2; sp=$3; shift 3; for kv in "$@"; do export "$kv"; done; cd /root/integ
    $PY /root/integ/tools/integrated/inkcmp/inkbench_d.py --arm lv02b-$t --out $D/$t --work /root/integ/ink/work/work-qwen4.jsonl.gz --plan /root/integ/ink/work/plan.json \\
      --passes 6:full --boot-engine $e --pack $KVP --spec $sp --drafter dflash2 ) || true
}
case $W in
  C1) WS=8; set -- BASALT_EXP_DRAFT_COST=1;;
  S4) WS=4; set -- X=1;;
  S6) WS=6; set -- X=1;;
  A1) WS=8; set -- BASALT_QWEN4_LV02_ADAPT=1 BASALT_QWEN4_LV02_ADAPT_UNION=$UN;;
  *) echo "FAIL: unknown winner $W" > $J/verdict.why; echo fail > $J/verdict; exit 0;;
esac
for r in 1 2 3; do corpus ctl$r $E_F 8 X=1; corpus win$r $LV $WS "$@"; done
{
ok=1
echo "winner arm: $W"
$ST - <<PY || ok=0
import json, sys
good = True
for r in (1, 2, 3):
    row = []
    for t in ("ctl", "win"):
        p = json.load(open(f"$D/{t}{r}/L6-full/pass.json"))
        g = p["n_requests"] == 185 and p["n_ok"] == 185 and p["n_failed"] == 0 and p["n_timed_out"] == 0
        good = good and g
        row.append(f"{t}{r} {p['n_ok']}/{p['n_requests']} wall {p['wall_s']:.1f} s = {185 / p['wall_s'] * 3600:.0f} tasks/GPU-hour")
    print(("ok: " if good else "FAIL: ") + "; ".join(row))
sys.exit(0 if good else 1)
PY
echo ok=$ok
} >> $J/verdict.why 2>&1
grep -q "^ok=1" $J/verdict.why && echo pass > $J/verdict || echo fail > $J/verdict
exit 0
'''.replace("@TAG@", a.tag).replace("@WSRC@", a.force_winner or "$(cat $SD/winner.txt 2>/dev/null)")
CAPRUN = '  probe cap$r $LV dflash8 "" BASALT_QWEN4_LV02_CAP=$D/cap$r BASALT_QWEN4_LV02_CAP_EVERY=50\n' if a.cap_eq else ""
CAPCHK = ("chkl $ST $TOOL equal $D/ctl1/probe.json $D/cap1/probe.json $D/cap2/probe.json\n"
          "chkl $ST $TOOL equal-conc --ctl $D/ctl1/probe.json $D/ctl2/probe.json --arm $D/cap1/probe.json $D/cap2/probe.json\n") if a.cap_eq else ""
EQ = EQ.replace("@CAPRUN@", CAPRUN).replace("@CAPCHK@", CAPCHK)
d = pathlib.Path(__file__).resolve().parent / "jobs"; d.mkdir(exist_ok=True)
for n, b in (("eq", EQ), ("screen", SCREEN), ("corpus", CORPUS)):
    p = d / f"job_{a.tag}_{n}.sh"; p.write_text(b); print(p)
