set -euo pipefail
umask 022
ulimit -c 0
: "${GPUQ_JOB_DIR:?}"
cd /tmp/opencode/starfire/stq4468
export TZ=America/Los_Angeles
export LD_LIBRARY_PATH=/run/opengl-driver/lib CUDA_MODULE_LOADING=LAZY
out="$PWD/runs/$GPUQ_JOB"
mkdir "$out"
exec >"$out/progress.log" 2>&1
trap 'echo "exit $? $(date -Is)"' EXIT
if systemctl is-active --quiet foxfire-qwen4;then exit 2;fi
p=long/clock120
sha256sum -c "$p/lock"
model=/home/celes/.local/share/starfire/packs/58b1cbd6/Qwen4-35B-A3B-STQ-4.000bpw-24GB.basalt
gpu=00000000:0C:00.0
smi(){ nvidia-smi -i "$gpu" "$@"; }
smi -q -d CLOCK,POWER >"$out/pre.txt"
sampler=
locked=0
cleanup(){
    rc=$?
    trap - EXIT
    set +e
    if [[ -n $sampler ]];then kill "$sampler";wait "$sampler";fi
    if ((locked));then
        smi -rgc || smi -rgc || rc=3
        smi -q -d CLOCK,POWER >"$out/post.txt" || rc=4
    fi
    echo "exit $rc $(date -Is)"
    exit "$rc"
}
trap cleanup EXIT
trap 'exit 143' TERM INT HUP
locked=1
nvidia-smi -i "$gpu" --query-gpu=timestamp,clocks.sm,clocks.mem,power.draw,temperature.gpu,utilization.gpu,clocks_event_reasons.sw_power_cap,clocks_event_reasons.hw_thermal_slowdown,clocks_event_reasons.sw_thermal_slowdown --format=csv,noheader,nounits -lms 100 >"$out/clocks.csv" &
sampler=$!
choice=
for spec in 2370:1 2100:1 1560:0 1230:0;do
    target=${spec%:*}
    mode=${spec#*:}
    entry=trial$target-$mode-base
    if ! smi -lgc "$target,$target" --mode="$mode";then continue;fi
    sleep 1
    timeout 70 python3 -B "$p/controlled.py" "$out/$entry" "$model" base 0
    sleep 1
    if python3 -B "$p/checkclock.py" "$out" "$entry" "$target";then choice=$entry;break;fi
done
if [[ -z $choice ]];then choice=$(python3 -B "$p/checkclock.py" "$out" best);fi
echo "$choice" >"$out/selected"
IFS=- read -r freq mode arm <<<"$choice"
target=${freq#trial}
smi -lgc "$target,$target" --mode="$mode"
sleep 1
smi -q -d CLOCK,POWER >"$out/locked.txt"
for entry in $(cat "$p/order");do
    date -Is
    timeout 65 python3 -B "$p/controlled.py" "$out/$entry" "$model" "${entry#*-}" 0
    kill -0 "$sampler"
done
python3 -B "$p/validate.py" "$out"
echo pass > "$GPUQ_JOB_DIR/verdict"
