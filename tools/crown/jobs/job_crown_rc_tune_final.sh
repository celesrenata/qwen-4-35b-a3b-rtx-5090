# CROWN step 3 confirmation of the combined choice from the one-at-a-time sweep: spec 2 + prefill 8192 (fin, repeated) and spec 3 + prefill 8192 (alt), against the untuned arm's two runs in job ...-tune-base. See job_crown_rc_tune.sh.
export TUNE_NAME=final
export TUNE_CORPUS='fin1|2|--prefill 8192|
fin2|2|--prefill 8192|
alt|3|--prefill 8192|'
export TUNE_MT='fin|2|--prefill 8192|
alt|3|--prefill 8192|'
. /var/lib/foxfire/crown/rc/jobs/job_crown_rc_tune.sh
