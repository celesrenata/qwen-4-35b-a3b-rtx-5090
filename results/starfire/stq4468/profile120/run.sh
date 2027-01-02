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
p=long/profile120
sha256sum -c "$p/lock"
model=/home/celes/.local/share/starfire/packs/58b1cbd6/Qwen4-35B-A3B-STQ-4.000bpw-24GB.basalt
nvidia-smi --query-gpu=name,driver_version,power.limit,memory.free --format=csv
for entry in 0-normal 1-oracle 2-oracle 3-normal;do
    date -Is
    timeout 115 python3 -B "$p/controlled.py" "$out/$entry" "$model" "${entry#*-}" 0
    head -1 "$out/$entry/kernels"
done
python3 -B "$p/validate.py" "$out"
echo pass > "$GPUQ_JOB_DIR/verdict"
