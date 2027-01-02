set -euo pipefail
inc=/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2
drv=$(nix-store -qd "$inc")
stage_engine() {
 local f pkg
 mkdir -p "$1/bin"
 cp engine/bin/basalt "$1/bin/"
 for f in serve tools data requirements.txt LICENSE bin/basalt-vision; do test -e "$inc/$f"; ln -s "$inc/$f" "$1/$f";done
 nix-store --add "$1" > "$1.path"
 pkg=$(cat "$1.path")
 test -f "$pkg/serve/server.py"
 cmp "$pkg/bin/basalt" engine/bin/basalt
 sha256sum "$pkg/bin/basalt" > "$1.sha256"
}
