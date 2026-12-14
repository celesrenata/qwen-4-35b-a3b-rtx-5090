#!/run/current-system/sw/bin/bash
# One 32K Nsight Systems pair: `generate` vs `serve` on identical ids and flags (SERVING_PATH.md section 4.3). PENDING-GPU.
# Run on esnixi inside a GPU session (results/revised/scripts/session_r0mkv.sh wraps it: stops inkling2-rtx, flock, deadman, restore):
#   flock -x /run/foxfire-gpu.lock bash session_r0mkv.sh serving-nsys 3000 bash nsys_pair.sh OUTDIR
# Needs: BASALT_BIN (INTEGRATED engine bin dir), MODEL (R0M-KV pack), IDS_FILE (comma ids), PROMPT_TEXT_FILE (text whose /tokenize == ids),
#        NSYS (pins/nsight.lock nsight_systems out + /bin/nsys). Refuses to start without the gate markers.
set -euo pipefail
OUT=${1:?outdir}
: "${BASALT_BIN:?}" "${MODEL:?}" "${IDS_FILE:?}" "${PROMPT_TEXT_FILE:?}" "${NSYS:?}"
REPO=${REPO:-$(cd "$(dirname "$0")/../../.." && pwd)}
python3 "$REPO/tools/infra/gpu_gate.py" "${GATE_R0MKV:?}" "${GATE_INTEGRATED:?}"
mkdir -p "$OUT"
ARGS=(--model "$MODEL" --kv nvfp4 --prefill 16384 --drafter mtp --ple-io ram --max-context 262144 --max-running 1 --prompt-cache 6 --seed 1)
NS=("$NSYS" profile --trace=cuda,nvtx,osrt --sample=none --force-overwrite=true)
# A: generate (one process, one request, max-new 1)
"${NS[@]}" -o "$OUT/generate" "$BASALT_BIN/basalt" "${ARGS[@]}" --tokens-file "$IDS_FILE" --max-new 1 --greedy > "$OUT/generate.out" 2> "$OUT/generate.log"
# B: serve (cold process; one request with the text of the same ids; max_tokens 1)
"${NS[@]}" -o "$OUT/serve" "$BASALT_BIN/basalt" serve "$MODEL" --port 18082 "${ARGS[@]:2}" > "$OUT/serve.out" 2> "$OUT/serve.log" &
SP=$!
for i in $(seq 1 120); do curl -sf localhost:18082/v1/models >/dev/null && break; sleep 5; done
export REPO
python3 - "$OUT" "$PROMPT_TEXT_FILE" <<'EOF'
import importlib.util, json, os, sys
spec = importlib.util.spec_from_file_location("run_cells", os.environ["REPO"] + "/results/revised/serving/run_cells.py")
rc = importlib.util.module_from_spec(spec); spec.loader.exec_module(rc)
json.dump(rc.serve_request("127.0.0.1", 18082, open(sys.argv[2]).read()), open(sys.argv[1] + "/serve-client.json", "w"))
EOF
kill -INT "$SP" || true; wait "$SP" || true
for k in generate serve; do
  "$NSYS" stats --report cuda_gpu_kern_sum --format csv --output "$OUT/$k" "$OUT/$k.nsys-rep" || true
done
python3 "$REPO/results/revised/serving/attribute.py" "$OUT/cells.json" --nsys-a "$OUT/generate_cuda_gpu_kern_sum.csv" --nsys-b "$OUT/serve_cuda_gpu_kern_sum.csv" > "$OUT/attribution.json" || true
echo "done $OUT"
