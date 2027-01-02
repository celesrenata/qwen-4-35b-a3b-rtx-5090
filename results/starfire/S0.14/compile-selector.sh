set -eo pipefail
export CUDA_VISIBLE_DEVICES=""
cmake -S engine -B obj -GNinja -DBASALT_MODELS=qwen4exp -DCMAKE_CUDA_ARCHITECTURES=120-real -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
ninja -C obj -j 10 qsa_topk_parity qsa_topk_active_parity qsa_two_pass_parity qsa_seg_parity basalt
