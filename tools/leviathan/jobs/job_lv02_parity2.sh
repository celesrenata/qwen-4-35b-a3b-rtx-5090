. /var/lib/foxfire/aftershock/jobs/a06/job_a06_common.sh
BN=/nix/store/4m0jh0i6n58jndxp1jcn3iqmc13ggiln-basalt-qwen4-lv02-tests-0.7.2/bin/lv02_stats_parity
[ "$(sha256sum $BN | cut -d" " -f1)" = 9cad156fcdac4b21ded9cdff0044c2f7fa1b7ee03eb9bf3598c3eb6396c9f6e7 ] || { echo "hash $BN" >&2; exit 2; }
L=/var/lib/foxfire/leviathan/lv02; D=$L/lv02-parity2; rm -rf $D; mkdir -p $D; J=$GPUQ_JOB_DIR
sha256sum $BN > $D/shas.txt
$BN > $D/out.txt 2>&1; echo $? > $D/rc
{
ok=1
[ "$(cat $D/rc)" = 0 ] && echo "ok: exit 0" || { echo "FAIL: exit $(cat $D/rc) (77 = no CUDA device)"; ok=0; }
line=$(grep -E '^lv02_stats_parity: [0-9]+ windows \([0-9]+ with a group of 9\+\), 0 mismatches$' $D/out.txt)
[ -n "$line" ] && echo "ok: $line" || { echo "FAIL: no summary line with 0 mismatches"; ok=0; }
w=$(echo "$line" | sed -E 's/.*\(([0-9]+) with.*/\1/'); [ "${w:-0}" -gt 0 ] && echo "ok: $w wide windows" || { echo "FAIL: no window with a group of 9+"; ok=0; }
grep -c '^mismatch' $D/out.txt | grep -qx 0 && echo "ok: no mismatch lines" || { echo "FAIL: mismatch lines"; ok=0; }
cat $D/out.txt
echo ok=$ok
} > $J/verdict.why 2>&1
grep -q "^ok=1" $J/verdict.why && echo pass > $J/verdict || echo fail > $J/verdict
exit 0
