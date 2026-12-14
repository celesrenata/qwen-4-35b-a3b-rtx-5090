export ENG=/nix/store/7rza1raywz8fccisvpj7zhbjw4anjdc9-basalt-qwen4-phx-fp8b-0.7.2 ESHA=db185cb2f09a17d3cdc45befe45ae974f2fd5bdcbed456661b7100a5c9d02d37 NAME=f812m
export CTX=1048576 SESS=12 PHASES=A,B,C,D CANCEL=2 WARM=2 SHORT=4 SHORT_CTX=524288 ARGS="--max-running 12 --prefill 8192 --spec 8 --drafter dflash2 --indexer-fp8 --expert-profile @PROF@ --kv-resident 40960 --kv-ram-pool-mib 70000 --slot-contexts 1048576x12 --vram-reserve-mib 128"
. /var/lib/foxfire/phoenix/jobs/job_conc.sh
