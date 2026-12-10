# AS-02 stage 1 termination probe (term_probe.py): ON engine vs control, same request sequence. Verdict = term_probe exit status (measured per-check comparisons).
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1
CW=/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2
CW_SHA=9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5
A2=/nix/store/h8z61w46j2y52adghgnvq84yhlq91kr6-basalt-qwen4-as02-0.7.2
A2_SHA=129a0015127505baf16fafd1e59e3d8b0fa8f0d739920d9c239a1c5b3515ba94
for p in "$CW $CW_SHA" "$A2 $A2_SHA"; do set -- $p; [ "$(sha256sum $1/bin/basalt | cut -d" " -f1)" = "$2" ] || { echo hash $1 >&2; exit 2; }; done
J=$GPUQ_JOB_DIR; bad=0
echo "c072w $CW $CW_SHA; as02 $A2 $A2_SHA" | tee $J/binary.txt
rm -rf /var/lib/foxfire/aftershock/as02/term
$SERVE_PY/bin/python3 /var/lib/foxfire/aftershock/term_probe.py --engine $A2 --control-engine $CW --serve-py $SERVE_PY --pack $KVP --out /var/lib/foxfire/aftershock/as02/term || bad=1
cp /var/lib/foxfire/aftershock/as02/term/term.json $J/ 2>/dev/null
if [ $bad = 0 ]; then echo pass > $J/verdict; else echo fail > $J/verdict; fi
exit 0
