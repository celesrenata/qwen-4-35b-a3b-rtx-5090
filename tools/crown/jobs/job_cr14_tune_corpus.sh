# CR-14 tuning, corpus arms around F (spec 8, max-running 6, default prefill): depth/width, concurrency/admission, prefill budget, hot cells. See job_cr14_tune.sh.
export TUNE_NAME=corpus
export TUNE_CORPUS='s6|6||
s4|4||
mr4|8|--max-running 4|
mr8|8|--max-running 8|
pf8192|8|--prefill 8192|
pf16384|8|--prefill 16384|
pf32768|8|--prefill 32768|
kvres|8|--kv-resident 40960|'
. /var/lib/foxfire/crown/cr14/jobs/job_cr14_tune.sh
