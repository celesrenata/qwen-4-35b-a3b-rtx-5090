set -eu
for name in baseline rounds recheck; do
 bash gpu.sh "$name"
done
