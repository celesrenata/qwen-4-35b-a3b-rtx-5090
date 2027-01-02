#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
root=$PWD
work=$(mktemp -d)
cp baseline/* "$work/"
cd "$work"
git init -q
for scope in uploads retry; do
 if python3 -I check.py "$scope" 2>/dev/null; then exit 1; fi
 echo "Confirmed pre-change failure $scope"
done
git apply --check "$root"/worker-{1,2}.patch
git apply "$root"/worker-{1,2}.patch
git apply --reverse --check "$root"/worker-{1,2}.patch
cmp check.py "$root/baseline/check.py"
for f in uploads.json retry.json; do cmp "$f" "$root/integrated/$f"; done
python3 -I check.py
echo "Replayed both patches in $work and matched the integrated files byte for byte."
