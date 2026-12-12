# CROWN step 3 sweep part 'base': one variable at a time around the untuned arm (spec 3 mtp, max-running 6 for the corpus / 2 for mtbench). See job_crown_rc_tune.sh.
export TUNE_NAME=base
export TUNE_CORPUS='base|3||
base2|3||'
export TUNE_MT='base|3||
base2|3||'
. /var/lib/foxfire/crown/rc/jobs/job_crown_rc_tune.sh
