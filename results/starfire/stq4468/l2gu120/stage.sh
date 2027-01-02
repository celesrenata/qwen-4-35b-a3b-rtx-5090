set -eu
src=/tmp/opencode/starfire/stq4468
p=$src/long/l2gu120
cp *.py run.sh gold.json inputs.json queue16.json "$p"
(cd "$src";sha256sum long/confidence120/bin/basalt long/isogu120/isolated/bin/basalt long/l2gu120/{fixed/bin/basalt,*.py,*.json,*.sh,fixed.cu,profile.cpp,profile.so})>lock
cp lock "$p"
head -2 lock|cmp - <(head -2 ../isogu120/lock)
