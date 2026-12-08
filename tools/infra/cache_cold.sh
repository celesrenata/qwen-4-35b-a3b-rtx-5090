#!/usr/bin/env bash
# Cold-store transfer test (run ON a gremlin, e.g. gremlin-3, from ~/ff-meas/build): copies the 539 store paths the HAWKEYE2 build needs
# (list: ssh gremlin-1 cat /tmp/ff-hk2-outs.txt, made with nix-store -qR --include-outputs DRV | grep -v .drv) into a throwaway local store
# /tmp/ff-cold over ssh-ng, then repeats to measure the warm hit. Removes /tmp/ff-cold first; delete it afterwards.
set -u
export NIX_SSHOPTS='-o StrictHostKeyChecking=accept-new'
S=/tmp/ff-cold
chmod -R u+w $S 2>/dev/null; rm -rf $S
L=$(ssh gremlin-1 cat /tmp/ff-hk2-outs.txt)
echo "requested $(echo $L | wc -w)"
t0=$(date +%s%N); nix copy --from ssh-ng://gremlin-1 --to $S $L > c3.log 2>&1; rc=$?; t1=$(date +%s%N)
echo "cold copy rc=$rc ms=$(( (t1-t0)/1000000 )) lines=$(grep -c '^copying path' c3.log) du_kB=$(du -sk $S | cut -f1)"
t0=$(date +%s%N); nix copy --from ssh-ng://gremlin-1 --to $S $L > c4.log 2>&1; t1=$(date +%s%N)
echo "warm repeat ms=$(( (t1-t0)/1000000 )) lines=$(grep -c '^copying path' c4.log)"
