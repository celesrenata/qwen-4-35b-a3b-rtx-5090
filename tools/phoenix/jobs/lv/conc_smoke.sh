export ENG=/nix/store/7rza1raywz8fccisvpj7zhbjw4anjdc9-basalt-qwen4-phx-fp8b-0.7.2 ESHA=db185cb2f09a17d3cdc45befe45ae974f2fd5bdcbed456661b7100a5c9d02d37 NAME=smoke
export CTX=32768 SESS=3 PHASES=A,B,C,D CANCEL=1 WARM=1 SHORT=1 SHORT_CTX=16384 ARGS="--max-running 3 --prefill 8192 --spec 8 --drafter dflash2 --indexer-fp8 --expert-profile @PROF@"
. /var/lib/foxfire/phoenix/jobs/job_conc.sh
