export ENG=/nix/store/x0rs6pki3cf8ysrdq3pw4y7xx4izwbvb-basalt-qwen4-crown-rc2-0.7.2 ESHA=549178402b3502e8d4b14c89157b93f59b97e69d930aad5a5883dc3ce88504ec NAME=h32
export CTX=262144 SESS=16 PHASES=A ARGS="--max-running 16 --prefill 8192 --spec 8 --drafter dflash2 --expert-profile @PROF@ --kv-resident 20480 --kv-ram-pool-mib 49152 --slot-contexts 262144x16 --vram-reserve-mib 128"
. /var/lib/foxfire/phoenix/jobs/job_conc.sh
