set -e
D=/var/lib/foxfire/phoenix/jobs; mkdir -p $D/h2; Q=/var/lib/foxfire/gpuq/bin/gpuq
HO=$1; HS=$2
PROF=/nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2/data/profiles/qwen4exp-40x256.prof
AF="BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0 BASALT_QWEN4_OWN_MIN_RING=1 BASALT_QWEN4_OWN_HEADROOM_MIB=256"
LINE="--max-context 262144 --max-running 16 --slot-contexts 262144x16 --kv-resident 20480 --kv-ram-pool-mib 49152 --vram-reserve-mib 128 --prefill 4096 --expert-profile $PROF"
cat > $D/h2/cap.sh <<EOF
export ENG_OVR=$HO ESHA_OVR=$HS $AF
NAME=phx3-h2-16x256k-pf4096 SPEC=dflash8 RES=20480 POOL=49152 SLOTS=262144x16 EXTRA_ARGS="--prefill 4096"
. /var/lib/foxfire/crown/cr15/jobs/job_cr15_cap.sh
EOF
mk() {
  cat > $D/h2/$3.sh <<EOF
export ENG=$HO ESHA=$HS $AF ENGSEL=H2 KIND=$1 TAGN=h2 SPEC=8 EXTRA="$LINE" RUN=$2 PREFILL="" LONG=""
. /var/lib/foxfire/phoenix/jobs/job_phx_run.sh
EOF
}
mk corpus r1 corpus-r1; mk corpus r2 corpus-r2; mk corpus r3 corpus-r3; mk stream r1 stream; mk mt r1 mt
cat > $D/h2/eq.sh <<EOF
export $AF
CR13_STEPS=eq TAG=eq-H2 NEW=ovr NEWE_OVR=$HO NEWE_SHA=$HS NEW_EXTRA="--kv nvfp4 $LINE" . /var/lib/foxfire/phoenix/jobs/job_phx_d.sh
EOF
cat > $D/h2/e4.sh <<EOF
export ARM=H2 KV=nvfp4 EXTRA="$LINE" E4_ENG=$HO E4_SHA=$HS $AF
. /var/lib/foxfire/phoenix/jobs/job_e4_noise.sh
EOF
for f in $D/h2/*.sh; do bash -n $f; done
C=$($Q submit phx3-h2-cap $D/h2/cap.sh --cap 3600); echo $C; sleep 1
R1=$($Q submit phx3-h2-corpus-r1 $D/h2/corpus-r1.sh --after $C --cap 3600); echo $R1; sleep 1
for j in corpus-r2 corpus-r3 stream eq mt e4; do $Q submit phx3-h2-$j $D/h2/$j.sh --after $R1 --cap 3600; sleep 1; done
