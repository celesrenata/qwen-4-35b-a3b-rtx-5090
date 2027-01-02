set -eu
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
c++ -O2 -std=c++20 -I"$1/include" test.cpp "$1/src/spec/draft_policy.cpp" "$1/src/spec/suffix_drafter.cpp" -o "$tmp/test"
STARFIRE_ADAPTIVE_VERIFY=0 "$tmp/test"
STARFIRE_ADAPTIVE_VERIFY=1 "$tmp/test" on
