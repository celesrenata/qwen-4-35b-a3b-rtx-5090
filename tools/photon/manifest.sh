#!/usr/bin/env bash
# SHA-256 manifest of the (gitignored) raw evidence: manifest.sh [DIR=results/photon] -> DIR/sha256.txt (paths relative to DIR)
set -euo pipefail
D="${1:-$(cd "$(dirname "$0")/../.." && pwd)/results/photon}"
cd "$D"
find raw -type f ! -name '.last-session' -print0 | sort -z | xargs -0 shasum -a 256 > sha256.txt
echo "$(wc -l < sha256.txt) files -> $D/sha256.txt"
