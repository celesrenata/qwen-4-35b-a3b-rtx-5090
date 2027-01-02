#!/usr/bin/env bash
set -euo pipefail
repo=$(realpath "${1:?pass an unpatched Basalt checkout}")
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
git -C "$repo" apply --check "$PWD/0001-greedy-lookup-8-16.patch"
(cd "$tmp" && git apply --include=src/program/serve/adaptive_verify.hpp -) <0001-greedy-lookup-8-16.patch
c++ -O2 -std=c++20 -I"$tmp/src/program/serve" -I"$repo/include" width_test.cpp \
    "$repo/src/spec/draft_policy.cpp" "$repo/src/spec/suffix_drafter.cpp" -o "$tmp/width_test"
STARFIRE_ADAPTIVE_VERIFY=0 "$tmp/width_test"
STARFIRE_ADAPTIVE_VERIFY=1 "$tmp/width_test" on
