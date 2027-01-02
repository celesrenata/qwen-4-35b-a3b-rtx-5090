set -euo pipefail
umask 022
ulimit -c 0
: "${GPUQ_JOB_DIR:?}"
cd /tmp/opencode/starfire/stq4468
export LD_LIBRARY_PATH=/run/opengl-driver/lib CUDA_MODULE_LOADING=LAZY
out="$PWD/runs/$GPUQ_JOB"
mkdir "$out"
exec >"$out/progress.log" 2>&1
if systemctl is-active --quiet foxfire-qwen4;then exit 2;fi
p=long/l2gu120/placement
sha256sum -c "$p/lock"
model=/home/celes/.local/share/starfire/packs/58b1cbd6/Qwen4-35B-A3B-STQ-4.000bpw-24GB.basalt
nvidia-smi --query-gpu=timestamp,clocks.sm,clocks.mem,power.draw,temperature.gpu,utilization.gpu --format=csv,noheader,nounits -lms 100 >"$out/clocks.csv" &
sampler=$!
trap 'echo "exit $? $(date -Is)";kill "$sampler" || :' EXIT
mark(){ echo "$1 $(date +%s.%N)"|tee -a "$out/phases"; }
live(){
    mark "$1"
    timeout 80 python3 -B "$p/controlled.py" "$out/$1" "$model" "${1#*-}" 0
}
for arm in diag0-A diag1-B diag2-C diag3-C diag4-B diag5-A;do live "$arm";done
mark done
python3 -B "$p/validate.py" "$out"
echo pass > "$GPUQ_JOB_DIR/verdict"
