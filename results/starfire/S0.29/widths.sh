set -eu
export W=/tmp/sf29-celes LD_LIBRARY_PATH=/run/opengl-driver/lib
"$W/obj/route_plan_parity" > route-test.log 2>&1
export TRACE=1
for n in 4 6 8 3 5 7; do
 WIDTH=$n bash campaign.sh short cap$n dflash2
 python3 -B validate.py cap$n $n
done
