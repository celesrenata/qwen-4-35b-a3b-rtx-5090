# PHOENIX A2 greedy identity, upstream main + --prefill 8192 vs incumbent
export BASALT_PYTHON_VERSIONS=any
CR13_STEPS=eq TAG=eq-U NEW=up NEW_EXTRA="--kv nvfp4 --prefill 8192" . /var/lib/foxfire/phoenix/jobs/job_phx_d.sh
