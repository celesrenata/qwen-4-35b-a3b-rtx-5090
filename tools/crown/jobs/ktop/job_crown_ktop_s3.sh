# CROWN KTOP-NORM stage 3: K16n (BASALT_QWEN4_KTOP=16 token_alpha) pilot plus slice, one job (submit with --cap 14400) and ONLY when the G2 decision of gate.py for K12n is CONTINUE.
# Same parts, tools and settings as s1 and s2 so the numbers are comparable with the K8 arm already in results.json; merge with `aggregate.py RUN --merge results.json`.
NEED_DFLASH=1
. /var/lib/foxfire/crown/ktop/jobs/ktop_lib.sh
hash_gates $KTOP_ENGINE $KTOP_ENGINE_SHA256
ret_selftest
TOOLS=$($PYX -c 'import json,sys; t=json.load(open(sys.argv[1]))["tools"]; print(" ".join(t["critical_ids"] + [t["known_regression_reported_separately"]]))' $SLICE)
mkarm K16n $KTOP_ENGINE $KTOP_ENGINE_SHA256
part_probe; part_speed; part_dflash; part_coding; part_tool "$TOOLS" 2; part_ret 80
finish s3 K16n
exit 0
