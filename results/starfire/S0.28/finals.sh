set -eu
source env.sh
unset SF26 SF26_FORCE TRACE ADAPT REDUCE CAND LONG TILES
ulimit -c 0
test "$(stat -Lc %s /proc/self/fd/8)" = 34384262390
function measure_case(){
 test ! -e STOP
 "$PY" -B -u bench.py "$@"
}
export REDUCE=1 CAND=256 ADAPT=1
case "$1" in
 main)
  LONG=1 measure_case tuned fp8 2 128
  SF26_FORCE=challenge.txt TRACE=1 measure_case rollback fp8 1 96
  measure_case repeat fp8 2 96
  ;;
 long) LONG=1 measure_case tuned fp8 2 128 ;;
 safety) SF26_FORCE=challenge.txt TRACE=1 measure_case rollback fp8 1 96;measure_case repeat fp8 2 96 ;;
 full) unset REDUCE CAND ADAPT; LONG=1 measure_case original fp8 1 128 ;;
 conf) unset REDUCE CAND; LONG=1 measure_case conf fp8 1 128 ;;
esac
