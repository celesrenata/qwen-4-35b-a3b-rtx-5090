set -eo pipefail
export CUDA_VISIBLE_DEVICES=""
cmake -S engine -B obj -GNinja -DBASALT_MODELS=qwen4exp -DCMAKE_CUDA_ARCHITECTURES=120-real -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
ninja -C obj -j 10 basalt dense_conv_norm_parity hc_fused_parity prefill_pinned_copy_test
