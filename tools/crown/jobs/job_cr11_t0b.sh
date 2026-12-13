# CR11 t0 resubmission (attempt 2) of the two parts that failed for harness defects in 20261212-124626-cr11-t0: acc (the engine's refusal of --draft-vocab on the
# whole-vocabulary head was graded as a load failure) and proposal (the test prints only FAIL lines; the grader required output). The eq, csuite and inert parts
# of that attempt passed and are not rerun; acc reads its default-head baseline from that attempt's eq/ directory.
export CR11_STEPS=hash,acc,proposal
export CR11_EQ_FROM=/var/lib/foxfire/crown/cr11/run-20261212-124626-cr11-t0
. /var/lib/foxfire/crown/cr11/jobs/job_cr11_t0.sh
