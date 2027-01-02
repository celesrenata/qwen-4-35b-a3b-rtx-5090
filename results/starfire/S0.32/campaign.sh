source env.sh
export PF=4096
case "$1" in
 pilot)
 /tmp/sf32-celes/obj/moe_ffn_parity > parity.log 2>&1
 python3 -B -u driver.py pilot ;;
 *) python3 -B -u driver.py "$@" ;;
esac
