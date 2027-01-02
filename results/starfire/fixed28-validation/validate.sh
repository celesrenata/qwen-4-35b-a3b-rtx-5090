set -euo pipefail
: "${GPUQ_JOB_DIR:?}"
umask 022
ulimit -c 0
cd /tmp/opencode/starfire/stq4468
p=/tmp/opencode/starfire/trace24.JSD1CN/validate28
out="$PWD/runs/$GPUQ_JOB"
mkdir "$out"
exec > "$out/progress.log" 2>&1
export TZ=America/Los_Angeles LD_LIBRARY_PATH=/run/opengl-driver/lib CUDA_MODULE_LOADING=LAZY
trap 'echo "exit $? $(date -Is)"' EXIT
if systemctl is-active --quiet foxfire-qwen4; then exit 2;fi
sha256sum --quiet -c "$p/validate.lock"
export BASALT_QSA_FP8_BUDGET_MULT=1
nvidia-smi --query-gpu=timestamp,clocks.sm,clocks.mem,power.draw,temperature.gpu,utilization.gpu,memory.used --format=csv,noheader,nounits -lms 100 >"$out/gpu.csv" &
sampler=$!
trap 'echo "exit $? $(date -Is)";kill "$sampler" || :' EXIT
timeout -k 5 175 python3 -B "$p/bench.py" "$out/bench" /home/celes/.local/share/starfire/packs/58b1cbd6/Qwen4-35B-A3B-STQ-4.000bpw-24GB.basalt
timeout -k 5 350 python3 -B "$p/long.py" "$out/long" /home/celes/.local/share/starfire/packs/58b1cbd6/Qwen4-35B-A3B-STQ-4.000bpw-24GB.basalt
for arm in shared-fp32 shared-fixed;do
    echo "$arm $(date -Is)"
    timeout -k 5 125 python3 -B "$p/probe.py" "$out/$arm" "$arm"
    for suite in continuation clean distributed; do mkdir -p "$out/$suite";done
    timeout -k 5 80 python3 -B "$p/probe3.py" "$out/continuation/$arm" "$arm"
    timeout -k 5 80 python3 -B "$p/probe2.py" "$out/clean/$arm" "$arm" clean
    timeout -k 5 80 python3 -B "$p/probe4.py" "$out/distributed/$arm" "$arm" clean
done
echo pass > "$GPUQ_JOB_DIR/verdict"
