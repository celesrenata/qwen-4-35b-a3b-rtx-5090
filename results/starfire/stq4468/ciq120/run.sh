set -euo pipefail
umask 022
ulimit -c 0
: "${GPUQ_JOB_DIR:?}"
cd /tmp/opencode/starfire/stq4468
p=long/ciq120.WiBDIa
export LD_LIBRARY_PATH=/run/opengl-driver/lib CUDA_MODULE_LOADING=LAZY TZ=America/Los_Angeles
out="$PWD/runs/$GPUQ_JOB"
mkdir "$out"
exec >"$out/progress.log" 2>&1
if systemctl is-active --quiet foxfire-qwen4; then exit 2; fi
sha256sum --quiet -c "$p/lock"
private=$(mktemp -d)
export FIXED_DATA="$private/fixed.bin"
nvidia-smi --query-gpu=timestamp,clocks.sm,clocks.mem,power.draw,temperature.gpu,utilization.gpu,memory.used --format=csv,noheader,nounits -lms 200 >"$out/clocks.csv" &
sampler=$!
trap 'echo "exit $? $(date -Is)";kill "$sampler" || :;rm -f "$FIXED_DATA" "$private/ref" "$private/test";rmdir "$private"' EXIT
tests=../overnight31/build31
rc=0
probe(){
  local name=$1 cap=$2;shift 2
  echo "$name $(date -Is)"
  if timeout -k 5 "$cap" "$@" >"$out/$name.txt" 2>&1;then echo "$name pass";else echo "$name failure $?";rc=1;fi
}
probe parity 90 "$tests/qsa_scores_parity" 5
probe snapshot 75 "$tests/conversation_snapshot_test"
for arm in fp32 x1 x2 repeat;do probe "$arm" 75 python3 -B "$p/score.py" "$out" "$arm"; done
model=/home/celes/.local/share/starfire/packs/58b1cbd6/Qwen4-35B-A3B-STQ-4.000bpw-24GB.basalt
echo "capture $(date -Is)"
timeout -k 5 70 python3 -B "$p/controlled.py" "$out/seed-capture" "$model" capture 0
for phase in 0-base 1-wide 2-wide 3-base;do
    bin=long/shared120/fixed/bin/wide
    export FIXED_OUTPUT="$private/test"
    if [[ $phase == 0-base ]];then FIXED_OUTPUT="$private/ref";fi
    if [[ $phase == *wide ]];then bin="$p/bin/fixed";fi
    REPLAY_FIXED=1 timeout -k 5 30 "$bin" >"$out/$phase.replay"
    grep -qx exact "$out/$phase.replay"
    cmp "$private/ref" "$FIXED_OUTPUT"
    sha256sum "$FIXED_OUTPUT" |cut -d' ' -f1 >>"$out/output.sha256"
done
for entry in 0-base 1-wide 2-wide 3-base 4-wide 5-base 6-base 7-wide;do
    date -Is
    timeout -k 5 65 python3 -B "$p/controlled.py" "$out/$entry" "$model" "${entry#*-}" 0
done
python3 -B "$p/validate.py" "$out"
if [[ $rc == 0 ]];then echo pass >"$GPUQ_JOB_DIR/verdict";fi
exit "$rc"
