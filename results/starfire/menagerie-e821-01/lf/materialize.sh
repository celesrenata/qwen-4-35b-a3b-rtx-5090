#!/usr/bin/env bash
# Run in the E821 lf directory. Reconstruct only the isolated overlay, never the engine checkout.
set -euo pipefail
base=/tmp/opencode/starfire/stq4468/port
diff_file=$PWD/../../../../patches/starfire/e821/qwen4-file-ending.patch
git -C "$base" apply --check "$diff_file"
dest=$(mktemp -d)
mkdir -p "$dest/serve/models"
for path in serve/models/__init__.py serve/models/qwen4.py serve/service_load.py; do
    cp "$base/$path" "$dest/$path"
done
(cd "$dest"; git apply "$diff_file")
while read -r digest path; do
    printf '%s  %s\n' "$digest" "$dest/${path#candidate/}" | sha256sum --quiet -c -
done < <(grep '  candidate/' inputs.lock)
if [[ -e candidate ]]; then
    diff -r "$dest" candidate
else
    mv "$dest" candidate
fi
