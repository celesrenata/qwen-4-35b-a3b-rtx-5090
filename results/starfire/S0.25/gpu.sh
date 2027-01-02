set -eu
source env.sh
exec "$PY" -B -u "$1.py" > "$1.log" 2>&1
