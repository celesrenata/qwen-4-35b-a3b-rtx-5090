# CROWN step 3 sweep part 'draft': one variable at a time around the untuned arm (spec 3 mtp, max-running 6 for the corpus / 2 for mtbench). See job_crown_rc_tune.sh.
export TUNE_NAME=draft
export TUNE_CORPUS='v24k|3|--draft-vocab @V24@|'
export TUNE_MT='v24k|3|--draft-vocab @V24@|'
. /var/lib/foxfire/crown/rc/jobs/job_crown_rc_tune.sh
