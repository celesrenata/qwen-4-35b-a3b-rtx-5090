set -e
python3 -B build.py "$1" >"$1.log" 2>&1 || { tail -12 "$1.log";exit 1; }
echo "$1 ready"
