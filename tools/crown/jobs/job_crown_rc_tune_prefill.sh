# CROWN step 3 sweep part 'prefill': one variable at a time around the untuned arm (spec 3 mtp, max-running 6 for the corpus / 2 for mtbench). See job_crown_rc_tune.sh.
export TUNE_NAME=prefill
export TUNE_CORPUS='pf8192|3|--prefill 8192|
pf16384|3|--prefill 16384|
pf32768|3|--prefill 32768|'
export TUNE_MT='pf8192|3|--prefill 8192|
pf32768|3|--prefill 32768|'
. /var/lib/foxfire/crown/rc/jobs/job_crown_rc_tune.sh
