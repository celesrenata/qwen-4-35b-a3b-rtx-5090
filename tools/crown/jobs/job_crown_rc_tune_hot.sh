# CROWN step 3 sweep part 'hot': one variable at a time around the untuned arm (spec 3 mtp, max-running 6 for the corpus / 2 for mtbench). See job_crown_rc_tune.sh.
export TUNE_NAME=hot
export TUNE_CORPUS='kvr20480|3|--kv-resident 20480|
kvr40960|3|--kv-resident 40960|
kvr81920|3|--kv-resident 81920|'
export TUNE_MT='kvr20480|3|--kv-resident 20480|
kvr81920|3|--kv-resident 81920|'
. /var/lib/foxfire/crown/rc/jobs/job_crown_rc_tune.sh
