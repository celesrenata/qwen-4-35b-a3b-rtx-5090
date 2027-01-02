set -eu
source env.sh
unset SF26 SF26_FORCE TRACE
ulimit -c 0
test "$(stat -Lc %s /proc/self/fd/8)" = 34384262390
function measure_engine(){
 "$PY" -B -u bench.py "$@"
}
case "$1" in
 startup)
  measure_engine oracle greedy 1 96
  measure_engine flashA stockdf 1 96
  TRACE=1 measure_engine spineA bf16 1 96
  ;;
 smoke) TRACE=1 measure_engine spineA bf16 1 96 ;;
 force)
  "$PY" -B - <<'PY'
import json,random
oracle={x['j']:x['ids'] for x in map(json.loads,open('oracle.jsonl'))}
idx=list(range(28));random.Random(20261228).shuffle(idx)
with open('challenge.txt','w') as f:
 for i,j in enumerate([0,18]+idx):
  assert len(oracle[j])>=8
  print(i%8,*oracle[j][:8],file=f)
PY
  SF26_FORCE=challenge.txt TRACE=1 measure_engine rollback bf16 1 96
  ;;
 bf16) measure_engine spineB bf16 2 96 ;;
 fp8) measure_engine spine8 fp8 2 96 ;;
 flash) measure_engine flashB dflash2 2 96 ;;
 stock) measure_engine flashC stockdf 1 96 ;;
 *) exit 2 ;;
esac
