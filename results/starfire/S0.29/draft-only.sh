set -eu
ulimit -c 0
export W=/tmp/sf29-celes LD_LIBRARY_PATH=/run/opengl-driver/lib
for i in 0 1;do
 test ! -e STOP
 LONG=1 REV=$i python3 -B -u draft_only.py solo$i dflash2 1 128
 python3 -B check29.py solo$i
done
