set -euo pipefail
umask 022
ulimit -c 0
: "${GPUQ_JOB_DIR:?submit through gpuq}"
cd /tmp/opencode/starfire/stq4468
export LD_LIBRARY_PATH=/run/opengl-driver/lib CUDA_MODULE_LOADING=LAZY
out="$PWD/runs/$GPUQ_JOB"
mkdir "$out"
exec >"$out/progress.log" 2>&1
trap 'echo "exit $? $(date -Is)"' EXIT
date -Is
if systemctl is-active --quiet foxfire-qwen4; then exit 2; fi
sha256sum -c binaries.sha256
sha256sum -c long/gap/checksums
sha256sum -c long/gather120/engines3
nvidia-smi --query-gpu=name,driver_version,power.limit,memory.free --format=csv
nv=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
stq=/home/celes/.local/share/starfire/packs/58b1cbd6/Qwen4-35B-A3B-STQ-4.000bpw-24GB.basalt
bench() {
    local label=$1 build=$2 depths=$3 reps=$4 pack=$stq
    local dir="$out/$label" engine="$PWD/$build/bin/basalt"
    if [[ $build == stock ]]; then pack=$nv; fi
    echo "$(date -Is) $label $build"
    mkdir "$dir"
    local -a runner=()
    if [[ $label == profile-* ]]; then
        runner=(env STARFIRE_ENGINE="$engine" STARFIRE_PROFILE="$dir/kernels.txt")
        engine="$PWD/long/gather120/profile32-engine"
    fi
    local -a cmd=("${runner[@]}" "$PWD/port/bin/basalt-bench" --engine "$engine" --model "$pack"
        --fixtures "$PWD/port/data/bench" --seed 4468 -p "$depths" -r "$reps"
        -o json --logs "$dir" -- --kv nvfp4 --max-context 73728 --prefill "$cap" --spec 0 --prompt-cache 0 --adapt-every 0 --expert-cache 10240
        --expert-profile "$PWD/port/data/profiles/qwen4exp-40x256.prof")
    printf '%q ' "${cmd[@]}" >"$dir/command"
    "${cmd[@]}" >"$dir/result.json" 2>"$dir/bench.log" || return 1
    if [[ $label == profile-* ]]; then gzip -1 "$dir/kernels.txt.trace"; fi
    nvidia-smi --query-gpu=power.limit,temperature.gpu,memory.free --format=csv
}
base=long/pair120/pairsmall
unset BASALT_I8_RASTER
cap=33536
p=long/gather120
phase=3
echo "$phase" >"$out/phase"
echo "$cap" >"$out/cap"
capture(){
    local a=$1
    local path="$p/$a"
    if [[ "$a" == reference ]];then path="$base";fi
    STARFIRE_CAPTURE=1 "$path/bin/moe_stq_test" 3>&1 >"$out/$a.parity" 2>&1 |sha256sum >"$out/$a.digest" || return 1
    grep -q 'Two-expert boundary exact PASS' "$out/$a.parity" && ! grep -q '^e3b0c442' "$out/$a.digest"
}
capture reference
bench profile-nvfp4 stock 65536 1
bench profile-opt "$base" 65536 1
bench profile-tile4Limit "$p/tile4Limit" 65536 1
for arm in $(cat "$p/arms$phase");do
    if capture "$arm" && cmp -s "$out/reference.digest" "$out/$arm.digest" && grep -q 'FP16 gather exact PASS' "$out/$arm.parity" && grep -q 'Two-expert boundary exact PASS' "$out/$arm.parity" && ! grep -q FAIL "$out/$arm.parity";then
        bench "profile-$arm" "$p/$arm" 65536 1
        echo "$arm" >>"$out/eligible"
    else
        echo "Rejected $arm"
    fi
done
selection=$(python3 -B "$p/pick3.py" "$out" "$phase")
read -r prior tuned <<<"$selection"
echo "$prior" >"$out/prior"
echo "$tuned" >"$out/winner"
for entry in 1-nvfp4 2-opt 3-prior 4-tuned 5-tuned 6-prior 7-opt 8-nvfp4;do
    case "${entry#*-}" in
        nvfp4) arm=stock ;;
        opt) arm=$base ;;
        prior) arm="$p/$prior" ;;
        tuned) arm="$p/$tuned" ;;
    esac
    bench "$entry" "$arm" 128,512,2048,8192,16384,65536 4
done
bench profile-checktuned "$p/$tuned" 65536 1
bench profile-checkprior "$p/$prior" 65536 1
bench profile-checkopt "$base" 65536 1
bench profile-checknvfp4 stock 65536 1
python3 -I "$p/score2.py" "$out" >"$out/report.json"
check_outputs() {
    local build=$1 tag=${1##*/}
    echo "$(date -Is) checking $tag"
    if ! python3 -I "$p/match.py" "$out/match-$tag" "$build" "$cap" "$stq";then
        echo "$tag incomplete" >>"$out/correctness"
        return
    fi
    if cmp -s "$out/match-pairsmall/tokens.json" "$out/match-$tag/tokens.json" &&
        cmp -s "$out/match-pairsmall/rows.txt" "$out/match-$tag/rows.txt";then
        echo "$tag exact" >>"$out/correctness"
    else
        echo "$tag mismatch" >>"$out/correctness"
    fi
}
for build in long/pair120/pairsmall "$base" "$p/$prior" "$p/$tuned";do
    if [[ ! -d "$out/match-${build##*/}" ]];then check_outputs "$build";fi
done
cat "$out/correctness"
python3 -I "$p/audit_stq_sweep.py" "$out" || exit 1
echo pass >"$GPUQ_JOB_DIR/verdict"
