export BASALT_QWEN4_OWN_MIN_RING=1 ENG=/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2 ESHA=14b9ff527b01aedc89ba93de775f85a227b3022d721e174355aa97bbd159f32b NAME=smoke
export CTX=32768 SESS=3 PHASES=A,B,C,D CANCEL=1 WARM=1 SHORT=1 SHORT_CTX=16384 ARGS="--max-running 3 --prefill 8192 --spec 8 --drafter dflash2 --indexer-fp8 --expert-profile @PROF@"
. /var/lib/foxfire/phoenix/jobs/job_conc.sh
