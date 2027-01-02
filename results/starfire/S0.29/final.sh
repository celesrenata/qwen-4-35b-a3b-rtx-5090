set -eu
# Independent cold starts and reverse sequence for the second pass.
export WIDTH="$1"
for pass in 0 1;do
 if ((pass));then order="dm tuned stock";else order="stock tuned dm";fi
 for arm in $order;do
  case $arm in
   stock) mode=stockdf ;;
   tuned) mode=dflash2 ;;
   dm) mode=dm ;;
  esac
  REV=$pass bash campaign.sh long "$arm$pass" "$mode" 1
  python3 -B check29.py "$arm$pass"
 done
done
