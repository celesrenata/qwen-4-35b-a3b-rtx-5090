source env.sh
export PF=${PF:-4096}
function run_case(){ python3 -B -u bench.py "$@"; }
function trial(){
 local tag=$1 mode=$2 phase=$3
 (
 export SF31_RANK=1 SF31_RECLAIM=1
 case "$mode" in
 stock) unset SF31_RANK SF31_RECLAIM;run_case "$tag" stock "$phase";exit;;
 pilot) export SF31_TRACE=1 SF31_PACK=1;;
 fixed) export BASALT_QWEN4_AS04_LANE1_VMM=0;;
 warm) export SF31_WARM="$(cat heat1.txt)";;
 bounded) export SF31_WARM="$(cat heat1.txt)" SF31_CAP=48;;
 even) export SF31_STEP=2 SF31_WARM="$(cat heat2.txt)";;
 four) export SF31_STEP=4 SF31_WARM="$(cat heat4.txt)";;
 fused) export SF31_PACK=1 SF31_WARM="$(cat heat1.txt)";;
 fixedeven) export BASALT_QWEN4_AS04_LANE1_VMM=0 SF31_STEP=2 SF31_WARM="$(cat heat2.txt)";;
 fixedfour) export BASALT_QWEN4_AS04_LANE1_VMM=0 SF31_STEP=4 SF31_WARM="$(cat heat4.txt)";;
 fixedpack) export BASALT_QWEN4_AS04_LANE1_VMM=0 SF31_PACK=1 SF31_WARM="$(cat heat1.txt)";;
 fixedwarm) export BASALT_QWEN4_AS04_LANE1_VMM=0 SF31_WARM="$(cat heat1.txt)";;
 rank) ;;
 *) exit 2;;
 esac
 run_case "$tag" test "$phase"
 )
}
case "$1" in
 validate)
 trial a1 stock repeat
 trial b1 fixedfour repeat
 trial b2 fixedfour repeat
 trial a2 stock repeat
 export PF=8192
 trial pressure fixedfour pressure
 ;;
 final)
 trial qualifying fixedfour pair
 python3 -B - <<'CHECK'
from analyze import *
b=read('stock');a=read('qualifying')
assert len(a)==len(b)==12 and all(a[i]['prompt_hash']==b[i]['prompt_hash'] and a[i]['ids']==b[i]['ids'] for i in b)
CHECK
 trial candidate fixedfour cold
 ;;
 start)
 /tmp/sf31-celes/obj/moe_ffn_parity > parity.log 2>&1
 trial pilot pilot pilot
 python3 -B rank.py > distribution.txt
 ;;
 screen)
 shift
 for mode in "$@";do trial "$mode" "$mode" pair || echo FAILED-$mode;done;;
 *) trial "$@";;
esac
