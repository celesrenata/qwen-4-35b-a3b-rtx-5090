set -eu
ulimit -c 0
export W=/tmp/sf29-celes LD_LIBRARY_PATH=/run/opengl-driver/lib
function trial(){
 test ! -e STOP
 python3 -B -u bench.py "$@"
}
case "$1" in
 screen)
 "$W/obj/dense_conv_norm_parity" >parity.log 2>&1
 trial stock stockdf 1 96
 trial off off 1 96
 trial fusion fuse 1 96
 trial capture graph 1 96
 trial w8 dflash2 1 96
 trial dmshort dm 1 96
 ;;
 widths)
 for w in 2 3 4 5 6 7;do WIDTH=$w trial w$w dflash2 1 96;done
 for k in 0.65 1.35 1.75;do SCALE=$k trial s$k dflash2 1 96;done
 ;;
 short) trial "$2" "$3" "${4:-1}" 96 ;;
 long) LONG=1 trial "$2" "$3" "${4:-1}" 128 ;;
 reference)
 LONG=1 trial target greedy 1 128
 LONG=1 trial df stockdf 2 128
 ;;
esac
