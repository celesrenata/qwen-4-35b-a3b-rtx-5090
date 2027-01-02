set -u
drv=$(nix-store -qd /nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2)
nice -n 10 nix-shell "$drv" --pure --run "bash compile-selector.sh" > "$1.log" 2>&1
rc=$?
echo $rc > "$1.exit"
tail -8 "$1.log"
exit "$rc"
