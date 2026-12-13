# CR-15 check C1 (docs/crown/CR15_RC2_PROTOCOL.md): tools/crown/cancel_probe.py (unchanged, as in gpuq 20261212-192720-crown-rc2-cancel), native and dflash,
# rc2 twice per mode (graded: every run VERDICT pass) and the incumbent c072w once per mode (record; a boot or flag refusal is recorded as such).
# Job verdict pass when all four rc2 runs pass; the incumbent's verdicts are written beside them and do not decide the job.
HERE=/var/lib/foxfire/crown/up3/jobs
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
R=/nix/store/x0rs6pki3cf8ysrdq3pw4y7xx4izwbvb-basalt-qwen4-crown-rc2-0.7.2; RS=549178402b3502e8d4b14c89157b93f59b97e69d930aad5a5883dc3ce88504ec
F=/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2; FS=9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt; KS=713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c
O=/var/lib/foxfire/crown/cr15/cancel-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
a=$(sha256sum $R/bin/basalt | cut -d" " -f1); b=$(sha256sum $F/bin/basalt | cut -d" " -f1); c=$(sha256sum $KVP | cut -d" " -f1)
echo "rc2 $a; incumbent $b; pack $c" | tee $O/hash.txt
[ "$a" = $RS ] && [ "$b" = $FS ] && [ "$c" = $KS ] || { echo hash mismatch; exit 2; }
OK=1
for run in rc2-native-1:$R:native rc2-dflash-1:$R:dflash rc2-native-2:$R:native rc2-dflash-2:$R:dflash inc-native:$F:native inc-dflash:$F:dflash; do
  n=${run%%:*}; rest=${run#*:}; e=${rest%%:*}; m=${rest#*:}
  $SERVE_PY/bin/python3 $HERE/cancel_probe.py --engine $e --serve-py $SERVE_PY --pack $KVP --prof $PROF --mode $m --out $O/$n > $O/$n.out 2>&1
  v=$(grep -h "^VERDICT" $O/$n.out | tail -1); echo "$n: ${v:-no verdict line (rc $?)}" | tee -a $O/summary.txt
  case $n in rc2-*) [ "$v" = "VERDICT pass" ] || OK=0;; esac
done
[ $OK = 1 ] && echo pass > $GPUQ_JOB_DIR/verdict
echo "job verdict: $(cat $GPUQ_JOB_DIR/verdict)"
exit 0
