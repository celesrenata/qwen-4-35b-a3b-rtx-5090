set -euo pipefail
inc=/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2
drv=$(nix-store -qd "$inc")
stage_engine() {
 mkdir -p "$1/bin"
 cp engine/bin/basalt "$1/bin/"
 for f in serve tools data requirements.txt LICENSE bin/basalt-vision; do test -e "$inc/$f"; ln -s "$inc/$f" "$1/$f";done
 nix-store --add "$1" > "$1.path"
 pkg=$(cat "$1.path")
 test -f "$pkg/serve/server.py"
 cmp "$pkg/bin/basalt" engine/bin/basalt
 sha256sum "$pkg/bin/basalt" > "$1.sha256"
}
for i in $(seq 1 240);do test ! -f build.ok || break; sleep 3;done
test -f build.ok
stage_engine restricted
cp trace.cpp engine/src/models/qwen4exp/decode/dflash2.cpp
cp segments.cpp engine/tests/kernels/segments.cpp
cat >> engine/CMakeLists.txt <<'EOF'

add_executable(sf_segments tests/kernels/segments.cpp)
target_link_libraries(sf_segments PRIVATE window_gemm kernels core CUDA::cudart)
EOF
nice -n 10 nix-shell "$drv" --pure --run 'CUDA_VISIBLE_DEVICES="" ninja -C obj -j 6 sf_segments basalt' > trace.log 2>&1
stage_engine counted
nix-store --add obj/sf_segments > segments.path
cat *.path; cat *.sha256
