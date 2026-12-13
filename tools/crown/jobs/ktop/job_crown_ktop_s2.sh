# CROWN KTOP-NORM stage 2 (slice), gpuq job crown-ktop-s2 (submit with --cap 10800 --after <s1 job id>). Arms K8 and K12n on the fixed slice (tools/crown/ktop/slice.json, Tier 1 discovery data):
# coding 40 tasks (inkbench_d.py, six workers), the four critical tool tasks and toolcall-act1-027 twice each (run_v2_agent.py rows, graded later raw and permission-filtered),
# 32K retrieval 80 prompts (lv05_ctxprobe.py, E4 settings, seeds 2000-2079). Plus K8ctl: the control engine crown-rc 11339b4b on the same coding slice (bitwise-equal greedy sanity check).
# Verdict pass when every arm booted with its banner lines and every part finished with its own lines matching the arm; gate G2 is gate.py's.
NEED_CTL=1
. /var/lib/foxfire/crown/ktop/jobs/ktop_lib.sh
hash_gates $KTOP_ENGINE $KTOP_ENGINE_SHA256
ret_selftest
TOOLS=$($PYX -c 'import json,sys; t=json.load(open(sys.argv[1]))["tools"]; print(" ".join(t["critical_ids"] + [t["known_regression_reported_separately"]]))' $SLICE)
for a in K8 K12n; do
  mkarm $a $KTOP_ENGINE $KTOP_ENGINE_SHA256
  part_probe; part_coding; part_tool "$TOOLS" 2; part_ret 80
done
mkarm K8ctl $CROWN_ENGINE $CROWN_ENGINE_SHA256
part_coding
finish s2 K8,K12n
exit 0
