set -eu
source env.sh
ulimit -c 0
export REDUCE=1 CAND=256 ADAPT=1 SF26=fp8
case "$1" in
 profile) PROFILE=$2 "$PY" -B -u trace28.py > "$2.profile" 2>&1 ;;
 short) "$PY" -B -u bench.py "$2" fp8 "${3:-1}" 96 ;;
 long) LONG=1 "$PY" -B -u bench.py "$2" fp8 "${3:-2}" 128 ;;
 ladder) bash run.sh ladder ;;
 safety) SF26_FORCE=challenge.txt TRACE=1 "$PY" -B -u bench.py rollback fp8 1 96 ;;
esac
