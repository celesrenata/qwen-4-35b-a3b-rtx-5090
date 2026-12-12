# CROWN step 3 sweep part 'width': one variable at a time around the untuned arm (spec 3 mtp, max-running 6 for the corpus / 2 for mtbench). See job_crown_rc_tune.sh.
export TUNE_NAME=width
export TUNE_CORPUS='w2|2||
w4|4||'
export TUNE_MT='w2|2||
w4|4||'
. /var/lib/foxfire/crown/rc/jobs/job_crown_rc_tune.sh
