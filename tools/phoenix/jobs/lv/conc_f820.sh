export BASALT_QWEN4_OWN_MIN_RING=1 ENG=/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2 ESHA=14b9ff527b01aedc89ba93de775f85a227b3022d721e174355aa97bbd159f32b NAME=f820
export CTX=262144 SESS=20 PHASES=A,B,C CANCEL=2 WARM=2 ARGS="--max-running 20 --prefill 8192 --spec 8 --drafter dflash2 --indexer-fp8 --expert-profile @PROF@ --kv-resident 40960 --kv-ram-pool-mib 49152 --slot-contexts 262144x20 --vram-reserve-mib 128"
. /var/lib/foxfire/phoenix/jobs/job_conc.sh
