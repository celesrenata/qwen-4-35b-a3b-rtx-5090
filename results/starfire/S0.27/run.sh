set -eu
source env.sh
unset SF26 SF26_FORCE TRACE ADAPT REDUCE CAND LONG
ulimit -c 0
test "$(stat -Lc %s /proc/self/fd/8)" = 34384262390
function run_bench(){
 test ! -e STOP
 "$PY" -B -u bench.py "$@"
}
case "$1" in
 ladder)
  LONG=1 run_bench target greedy 1 128
  LONG=1 run_bench df stockdf 2 128
  ;;
 tiles)
  TRACE=1 TILES=1 REDUCE=1 CAND=256 run_bench tile fp8 1 96
  TRACE=1 TILES=1 ADAPT=1 REDUCE=1 CAND=256 run_bench smart fp8 1 96
  ;;
 screen)
  TRACE=1 run_bench direct fp8 1 96
  for k in 128 256 512 1024;do
   REDUCE=1 CAND=$k run_bench v$k fp8 1 96
  done
  ADAPT=1 REDUCE=1 CAND=256 TRACE=1 run_bench adapt fp8 1 96
  run_bench flash stockdf 1 96
  ;;
 force)
  SF26_FORCE=challenge.txt TRACE=1 REDUCE=1 CAND=$2 run_bench rollback fp8 1 96
  ;;
 short) shift; run_bench "$@" ;;
 long) shift; LONG=1 run_bench "$@" ;;
 tuned) REDUCE=1 CAND=$2 LONG=1 run_bench "$3" fp8 "$4" 128 ;;
 repeat) REDUCE=1 CAND=$2 run_bench repeat fp8 2 96 ;;
esac
