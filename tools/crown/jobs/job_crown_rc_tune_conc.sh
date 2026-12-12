# CROWN step 3 sweep part 'conc': one variable at a time around the untuned arm (spec 3 mtp, max-running 6 for the corpus / 2 for mtbench). See job_crown_rc_tune.sh.
export TUNE_NAME=conc
export TUNE_CORPUS='mr4|3|--max-running 4|
mr8|3|--max-running 8|'
export TUNE_MT='mr1|3|--max-running 1|
mr4|3|--max-running 4|'
. /var/lib/foxfire/crown/rc/jobs/job_crown_rc_tune.sh
