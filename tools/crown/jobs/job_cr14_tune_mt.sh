# CR-14 tuning, mtbench arms around F: prefix cache (--prompt-cache 2, --conversation-cache-mib 8192), concurrency 2, prefill 8192. See job_cr14_tune.sh. Control = job_mtbench_control.sh runs r1, r2.
export TUNE_NAME=mt
export TUNE_CORPUS=''
export TUNE_MT='pc2|8|--prompt-cache 2 --conversation-cache-mib 8192|
mr2|8|--max-running 2|
pf8192|8|--prefill 8192|
pc2mr2|8|--prompt-cache 2 --conversation-cache-mib 8192 --max-running 2|'
. /var/lib/foxfire/crown/cr14/jobs/job_cr14_tune.sh
