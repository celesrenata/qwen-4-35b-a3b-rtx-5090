#!/usr/bin/env python3
"""LV-02: write the gpuq job that runs lv02_stats_parity (plan-stats kernel against its CPU reference) on the RTX 5090.
  mk_lv02_parity_job.py --tests /nix/store/...-basalt-qwen4-lv02-tests-0.7.2 --sha HEX [--out FILE]
Verdict `pass` needs exit 0 (exit 77 = no device is a failure here), the test's own summary line with 0 mismatches and at least one window with a group
of 9+ entries, and the binary's sha256 to match.  The check reads the test's own printed counts, not the exit code alone."""
import argparse, pathlib
ap = argparse.ArgumentParser()
ap.add_argument("--tests", required=True); ap.add_argument("--sha", required=True)
ap.add_argument("--tag", default="lv02-parity")
ap.add_argument("--out", default=str(pathlib.Path(__file__).parent / "jobs" / "job_lv02_parity.sh"))
a = ap.parse_args()
JOB = f'''. /var/lib/foxfire/aftershock/jobs/a06/job_a06_common.sh
BN={a.tests}/bin/lv02_stats_parity
[ "$(sha256sum $BN | cut -d" " -f1)" = {a.sha} ] || {{ echo "hash $BN" >&2; exit 2; }}
L=/var/lib/foxfire/leviathan/lv02; D=$L/{a.tag}; rm -rf $D; mkdir -p $D; J=$GPUQ_JOB_DIR
sha256sum $BN > $D/shas.txt
$BN > $D/out.txt 2>&1; echo $? > $D/rc
{{
ok=1
[ "$(cat $D/rc)" = 0 ] && echo "ok: exit 0" || {{ echo "FAIL: exit $(cat $D/rc) (77 = no CUDA device)"; ok=0; }}
line=$(grep -E '^lv02_stats_parity: [0-9]+ windows \\([0-9]+ with a group of 9\\+\\), 0 mismatches$' $D/out.txt)
[ -n "$line" ] && echo "ok: $line" || {{ echo "FAIL: no summary line with 0 mismatches"; ok=0; }}
w=$(echo "$line" | sed -E 's/.*\\(([0-9]+) with.*/\\1/'); [ "${{w:-0}}" -gt 0 ] && echo "ok: $w wide windows" || {{ echo "FAIL: no window with a group of 9+"; ok=0; }}
grep -c '^mismatch' $D/out.txt | grep -qx 0 && echo "ok: no mismatch lines" || {{ echo "FAIL: mismatch lines"; ok=0; }}
cat $D/out.txt
echo ok=$ok
}} > $J/verdict.why 2>&1
grep -q "^ok=1" $J/verdict.why && echo pass > $J/verdict || echo fail > $J/verdict
exit 0
'''
pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
pathlib.Path(a.out).write_text(JOB)
print(a.out)
