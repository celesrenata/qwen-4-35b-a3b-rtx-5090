set -eo pipefail
export CUDA_VISIBLE_DEVICES=""
cmake -S engine -B obj -GNinja -DBASALT_MODELS=qwen4exp -DCMAKE_CUDA_ARCHITECTURES=120-real -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
ninja -C obj -j 10 router_top10_parity route_plan_parity route_window_parity basalt moe_ffn_parity kv_stream_parity qwen4exp_kv_stream_refusal_test
