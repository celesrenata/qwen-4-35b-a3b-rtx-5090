#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
repo=$1
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
rev=b10bb5c4e559155273970451ce51dd3029fcb9c5
git -C "$repo" archive "$rev" include/basalt/spec src/spec tests/spec | tar -x -C "$tmp"
build() {
    c++ -std=c++20 -O3 -I"$tmp/include" -I"$repo/include" "$1.cpp" "$tmp/src/spec/draft_policy.cpp" "$tmp/src/spec/suffix_drafter.cpp" "$tmp/tests/spec/draft_policy_test.cpp" -o "$tmp/$1"
}
build replay
rc=0
"$tmp/replay" >"$tmp/original.log" || rc=$?
test "$rc" = 1
grep 'bad cost at .*: inf' "$tmp/original.log"
(cd "$tmp" && git apply -) <5696.patch
build replay
"$tmp/replay"
build mixed
"$tmp/mixed"
