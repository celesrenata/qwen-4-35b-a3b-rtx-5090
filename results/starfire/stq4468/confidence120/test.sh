set -eu
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
c++ -std=c++17 -Wall -Wextra -Werror test.cpp -o "$tmp/check"
"$tmp/check"
mkdir -p "$tmp/src/program/serve"
cp "$1/src/program/serve/slot_window.cpp" "$1/src/program/serve/session_request.cpp" "$tmp/src/program/serve/"
patch -s -d "$tmp" -p1 --fuzz=0 < ../adaptive120/v2/adaptive.patch
patch -s -d "$tmp" -p1 --fuzz=0 <confidence.patch
cmp "$tmp/src/program/serve/confidence.hpp" confidence.hpp
