# CROWN KTOP-NORM harness dry run, gpuq job crown-ktop-dry (submit with --cap 1800). The CONTROL engine crown-rc (11339b4b...) as arm K8 (no ktop code path), three items:
# one 32K coding task of the slice (inkbench_d.py), toolcall-ask-011 once (run_v2_agent.py rows), one 32K retrieval prompt (seed 2000, lv05_ctxprobe.py). The job proves the harness
# runs and writes the files the graders read; the graded numbers (validated count, raw and filtered tool grades, retrieval slots) are produced afterwards on the Mac by tools/crown/ktop/grade.py.
# Verdict pass when each part finished with its banner lines matching the arm and its output files exist (aggregate.py verdict --stage dry).
. /var/lib/foxfire/crown/ktop/jobs/ktop_lib.sh
hash_gates $CROWN_ENGINE $CROWN_ENGINE_SHA256
ret_selftest
CODING_IDS=$($PYX -c 'import json,sys; print([i for i in json.load(open(sys.argv[1]))["coding"]["ids"] if "-32-" in i][0])' $SLICE)
mkarm K8 $CROWN_ENGINE $CROWN_ENGINE_SHA256
part_coding; part_tool "toolcall-ask-011" 1; part_ret 1
finish dry K8
exit 0
