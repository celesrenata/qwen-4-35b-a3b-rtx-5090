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
p=long/spec120
sha256sum -c "$p/lock2"
model=/home/celes/.local/share/starfire/packs/58b1cbd6/Qwen4-35B-A3B-STQ-4.000bpw-24GB.basalt
nvidia-smi --query-gpu=name,driver_version,power.limit,memory.free --format=csv
fail=0; i=0
for entry in 1-8 1-10 1-14 16-14 16-10 16-8 16-8 16-10 16-14 1-14 1-10 1-8;do
    i=$((i+1)); date -Is
    timeout 110 python3 -I "$p/balanced.py" "$out/$i-$entry" "$model" "${entry#*-}" "${entry%-*}" 1 || { tail -5 "$out/$i-$entry/engine.log";fail=1; }
done
test "$fail" = 0
python3 -I "$p/validate.py" "$out"
echo pass >"$GPUQ_JOB_DIR/verdict"
