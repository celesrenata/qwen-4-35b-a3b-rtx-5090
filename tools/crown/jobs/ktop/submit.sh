#!/bin/bash
# gpuq submissions of the KTOP stages (policy: docs/OPERATING_POLICY.md; no windows, no authorization, no completion markers). Usage: submit.sh dry|s1|s2 [JOBID_AFTER]|s3
# s2 runs --after s1 only as a technical prerequisite (the G1 decision is read from results.json by gate.py before it is submitted); s3 only after the G2 CONTINUE decision.
G=/var/lib/foxfire/gpuq/bin/gpuq; D=/var/lib/foxfire/crown/ktop/jobs
case $1 in
  dry) ssh root@192.168.133.3 "$G submit crown-ktop-dry $D/job_crown_ktop_dry.sh --cap 1800";;
  s1)  ssh root@192.168.133.3 "$G submit crown-ktop-s1 $D/job_crown_ktop_s1.sh --cap 5400";;
  s2)  ssh root@192.168.133.3 "$G submit crown-ktop-s2 $D/job_crown_ktop_s2.sh --cap 10800 ${2:+--after $2}";;
  s3)  ssh root@192.168.133.3 "$G submit crown-ktop-s3 $D/job_crown_ktop_s3.sh --cap 14400";;
  *) echo "usage: $0 dry|s1|s2 [after]|s3" >&2; exit 2;;
esac
