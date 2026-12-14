export BASALT_QWEN4_OWN_MIN_RING=1 ENG=/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2 ESHA=14b9ff527b01aedc89ba93de775f85a227b3022d721e174355aa97bbd159f32b NAME=f812m
export CTX=1048576 SESS=12 PHASES=A,B,C,D CANCEL=2 WARM=2 SHORT=4 SHORT_CTX=524288 ARGS="--max-running 12 --prefill 8192 --spec 8 --drafter dflash2 --indexer-fp8 --expert-profile @PROF@ --kv-resident 40960 --kv-ram-pool-mib 70000 --slot-contexts 1048576x12 --vram-reserve-mib 128"
. /var/lib/foxfire/phoenix/jobs/job_conc.sh
