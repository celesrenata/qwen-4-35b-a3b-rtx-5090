# PHOENIX profile H D3
export BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
CR13_STEPS=eq TAG=eq-H NEW=rc2 NEW_EXTRA="--kv nvfp4 --max-context 262144 --max-running 16 --slot-contexts 262144x16 --kv-resident 20480 --kv-ram-pool-mib 49152 --vram-reserve-mib 128 --prefill 8192 --expert-profile /nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2/data/profiles/qwen4exp-40x256.prof" . /var/lib/foxfire/phoenix/jobs/job_phx_d.sh
