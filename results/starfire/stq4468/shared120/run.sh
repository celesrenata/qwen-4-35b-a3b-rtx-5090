set -euo pipefail
umask 022
ulimit -c 0
: "${GPUQ_JOB_DIR:?}"
cd /tmp/opencode/starfire/stq4468
export LD_LIBRARY_PATH=/run/opengl-driver/lib CUDA_MODULE_LOADING=LAZY
out="$PWD/runs/$GPUQ_JOB"
mkdir "$out"
exec >"$out/progress.log" 2>&1
trap 'echo "exit $? $(date -Is)"' EXIT
if systemctl is-active --quiet foxfire-qwen4;then exit 2;fi
p=long/shared120
sha256sum -c "$p/lock"
model=/home/celes/.local/share/starfire/packs/58b1cbd6/Qwen4-35B-A3B-STQ-4.000bpw-24GB.basalt
nvidia-smi --query-gpu=name,driver_version,power.limit,memory.free --format=csv
private=$(mktemp -d)
export FIXED_DATA="$private/fixed.bin"
nvidia-smi --query-gpu=timestamp,clocks.sm,clocks.mem,power.draw,temperature.gpu,utilization.gpu --format=csv,noheader,nounits -lms 100 >"$out/clocks.csv" &
sampler=$!
trap 'echo "exit $? $(date -Is)";kill "$sampler" || :;rm -f "$FIXED_DATA" "$private/ref" "$private/test";rmdir "$private"' EXIT
timeout 80 python3 -B "$p/controlled.py" "$out/seed-capture" "$model" capture 0
for phase in 0-base 1-wide 2-wide 3-base;do
    bin=basalt
    export FIXED_OUTPUT="$private/ref"
    if [[ $phase == *wide ]];then bin=wide;FIXED_OUTPUT="$private/test";fi
    REPLAY_FIXED=1 timeout 30 "$p/fixed/bin/$bin" >"$out/$phase.replay"
    grep -qx exact "$out/$phase.replay"
    if [[ $phase != 0-base ]];then cmp "$private/ref" "$private/test";fi
    sha256sum "$FIXED_OUTPUT" |cut -d' ' -f1 >>"$out/output.sha256"
done
for entry in 0-base 1-wide 2-wide 3-base 4-wide 5-base 6-base 7-wide diag0-base diag1-wide diag2-wide diag3-base;do
    date -Is
    timeout 70 python3 -B "$p/controlled.py" "$out/$entry" "$model" "${entry#*-}" 0
done
python3 -B "$p/validate.py" "$out"
echo pass > "$GPUQ_JOB_DIR/verdict"
