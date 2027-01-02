set -eo pipefail
p=long/gather120
n=$1
{ sha256sum long/gather120/tile4Limit/bin/basalt long/pair120/pairsmall/bin/moe_stq_test long/pair120/pairsmall/bin/basalt long/gather120/match.py long/pair120/pairsmall/bin/basalt "$p"/{profile32-engine,profile32.so,merged.py,compare.py,score2.py,audit_stq_sweep.py,arms$n,pick3.py,run$n.sh};for arm in $(cat $p/arms$n);do sha256sum "$p/$arm/bin/"*;done; } >"$p/engines$n"
