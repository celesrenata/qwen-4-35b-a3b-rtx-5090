set -eu
ulimit -c 0
export LD_LIBRARY_PATH=/run/opengl-driver/lib CUDA_MODULE_LOADING=LAZY
export BASALT_QWEN4_AS04_GRAPH_MIB=0 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_OWN_MIN_RING=1 BASALT_QWEN4_PROMPT_WHOLE=1
function run_case(){ python3 -B -u bench.py "$@"; }
case "$1" in
 diagnostics)
 run_case coldref stock reverse
 run_case tunedprof index profile
 run_case tunedtime index timing
 run_case stocktime stock timing
 ;;
 start)
 /tmp/sf30-celes/obj/moe_ffn_parity > parity.log 2>&1
 run_case smoke stock smoke
 run_case prof base profile
 ;;
 screen)
 shift
 for k in "$@";do run_case "$k" "$k" screen;done ;;
 *) run_case "$@" ;;
esac
