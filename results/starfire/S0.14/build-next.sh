set -eo pipefail
while [ ! -e baseline.exit ]; do sleep 3; done
test "$(cat baseline.exit)" = 0
function stage_binary() {
  mkdir "$1" "$1/bin"
  cp engine/bin/basalt "$1/bin"
  for p in serve data tools requirements.txt LICENSE bin/basalt-vision; do ln -s "$inc/$p" "$1/$p"; done
  sha256sum "$1/bin/basalt" > "$1.sha256"
  nix-store --add "$1" > "$1.path"
}
inc=/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2
stage_binary control
python3 diag.py
bash build.sh diagnostic
stage_binary diagnostic
for f in src/models/qwen4exp/kernels/hc_fused.cu tests/models/qwen4exp/kernels/hc_fused_parity.cpp src/models/qwen4exp/prefill/routing.cpp src/models/qwen4exp/prefill/stream_copy.hpp tests/models/qwen4exp/prefill/prefill_pinned_copy_test.cpp src/kernels/cuda/dense_ops.cu include/basalt/kernels/dense_ops.hpp src/models/qwen4exp/decode/dflash2.cpp tests/kernels/dense_conv_norm_parity.cpp CMakeLists.txt; do cp "ports/$f" "engine/$f"; done
sed -i 's/-j 10 basalt$/-j 10 basalt dense_conv_norm_parity hc_fused_parity prefill_pinned_copy_test/' compile.sh
bash build.sh experiments
obj/prefill_pinned_copy_test > copy-test.log
stage_binary experiments
for t in dense_conv_norm_parity hc_fused_parity; do nix-store --add obj/$t > $t.path; done
echo done
