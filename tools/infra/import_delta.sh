#!/usr/bin/env bash
# Closure/delta export-import timing into a throwaway store /tmp/ff-imp (run ON a gremlin; gremlin-1 is the source). Mirrors what is done on esnixi
# with `nix-store --import`, minus the network hop to esnixi, which was not measured (esnixi is off limits during BREAKOUT).
set -u
O=/nix/store/f684c4asqqcb8cfsmi0j92xniqwz81i6-basalt-qwen4-up07-hawkeye2-0.7.0
S=/tmp/ff-imp
chmod -R u+w $S 2>/dev/null; rm -rf $S
ms() { echo $(( ($2-$1)/1000000 )); }
# (a) full closure export on g1 streamed into a throwaway store on this host
t0=$(date +%s%N)
ssh -n gremlin-1 "nix-store --export \$(nix-store -qR $O)" | nix-store --store $S --import > imp-a.log 2>&1; rc=$?
t1=$(date +%s%N)
echo "(a) full closure (18 paths) export|import rc=$rc ms=$(ms $t0 $t1)"
# (b) delta: wipe only the output, keep the 17 other paths, re-import the single path
chmod -R u+w $S/nix/store/$(basename $O) 2>/dev/null; nix-store --store $S --delete $O > /dev/null 2>&1 || echo "delete via store failed"
t0=$(date +%s%N)
ssh -n gremlin-1 "nix-store --export $O" > delta.nar-export; t1=$(date +%s%N)
echo "(b1) delta export to file ms=$(ms $t0 $t1) bytes=$(stat -c %s delta.nar-export)"
t0=$(date +%s%N); nix-store --store $S --import < delta.nar-export > imp-b.log 2>&1; rc=$?; t1=$(date +%s%N)
echo "(b2) delta import rc=$rc ms=$(ms $t0 $t1)"
t0=$(date +%s%N); nix-store --store $S --verify-path $O; echo "verify-path rc=$? ms=$(ms $t0 $(date +%s%N))"
echo "zstd -3 size of delta: $(zstd -3 -c delta.nar-export 2>/dev/null | wc -c)"
chmod -R u+w $S; rm -rf $S delta.nar-export
