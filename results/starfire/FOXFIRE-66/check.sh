set -eu
patch --batch --dry-run -p1 -d base64 <performance.patch
bin=$(mktemp)
trap 'rm -f "$bin"' EXIT
g++ -std=c++17 -O2 -Wall -Wextra -Werror -Ibase64/include check.cpp -o "$bin"
"$bin"
