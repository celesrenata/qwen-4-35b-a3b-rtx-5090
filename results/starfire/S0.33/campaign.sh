source env.sh
export PF=${PF:-4096}
if [ "$1" = pilot ];then /tmp/sf33-celes/obj/moe_ffn_parity > parity.log 2>&1;fi
if [ "$1" = gdn ];then SF34_CHAIN=1 SF34_NORM=128 /tmp/sf33-celes/obj/gdn_seg_split_parity > ../S0.34/parity.log 2>&1;shift;fi
exec python3 -B -u driver.py "$@"
