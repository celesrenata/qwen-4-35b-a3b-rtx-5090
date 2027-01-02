set -euo pipefail
inc=/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2
while [ ! -e baseline.exit ]; do sleep 3; done
test "$(cat baseline.exit)" = 0
function stage_binary() {
  mkdir "$1" "$1/bin"
  cp engine/bin/basalt "$1/bin"
  for p in serve data tools requirements.txt LICENSE bin/basalt-vision; do test -e "$inc/$p"; ln -s "$inc/$p" "$1/$p"; done
  sha256sum "$1/bin/basalt" > "$1.sha256"
  nix-store --add "$1" > "$1.path"
}
obj/prefill_pinned_copy_test > copy-test.log
stage_binary experiments
for t in dense_conv_norm_parity hc_fused_parity; do nix-store --add obj/$t > $t.path; done
echo done
