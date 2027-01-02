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
p=long/adapt120/transition
sha256sum -c "$p/lock"
model=/home/celes/.local/share/starfire/packs/58b1cbd6/Qwen4-35B-A3B-STQ-4.000bpw-24GB.basalt
nvidia-smi --query-gpu=name,driver_version,power.limit,memory.free --format=csv
i=0
for entry in 1-base 1-adaptive 1-wide 16-wide 16-adaptive 16-base 16-base 16-adaptive 16-wide 1-wide 1-adaptive 1-base;do
    i=$((i+1));date -Is
    spec=14
    if [[ ${entry#*-} == base ]]; then spec=8;fi
    timeout 105 python3 -I "$p/mixed.py" "$out/$i-$entry" "$model" "$spec" "${entry%-*}" "${entry#*-}"
done
python3 -I "$p/validate.py" "$out"
echo pass >"$GPUQ_JOB_DIR/verdict"
