set -eu
O=$1
E=$2
source path.sh
source ask.sh
SP=$(dirname "$(dirname "$py")")
NSYS=/nix/store/3zhw2mh5w7jdfxsbrm12jk9ldwry6jlm-cuda13.3-nsight_systems-2026.1.3.425/target-linux-x64/nsys
S=ff61$$
mkdir "$O/home"
export HOME=$O/home
read -r P PR < <("$py" -c 'from common import pack,prof;print(pack,prof)')
trap '"$NSYS" shutdown --session="$S" || true' EXIT
"$NSYS" launch --session-new="$S" --trace=cuda "$E/bin/basalt" serve "$P" --python "$py" --port 18596 --max-context 262144 --max-running 16 --prefill 8192 --kv nvfp4 --greedy --gpu 0 --spec 8 --drafter dflash2 --expert-profile "$PR" --kv-resident 40960 --kv-ram-pool-mib 49152 --vram-reserve-mib 128 --indexer-fp8 > "$O/server.out" 2>&1 &
PID=$!
for i in {1..150};do
 if curl -fs -m 2 http://127.0.0.1:18596/v1/models|grep -q '"loaded"';then break;fi
 kill -0 "$PID" || exit 1
 sleep 1
done
ask 8000 warm-ff61 > "$O/warm.txt"
sleep 2
"$NSYS" start --session="$S" --output="$O/prof"
ask 32000 trace-ff61 > "$O/ask.txt"
sleep 2
"$NSYS" stop --session="$S"
sleep 5
"$NSYS" shutdown --session="$S"
trap - EXIT
"$NSYS" stats --report cuda_gpu_kern_sum,cuda_gpu_mem_size_sum "$O/prof.nsys-rep" > "$O/stats.txt"
