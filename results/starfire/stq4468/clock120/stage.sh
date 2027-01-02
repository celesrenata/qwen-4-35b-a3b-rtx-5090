set -eu
src=/tmp/opencode/starfire/stq4468
p=$src/long/clock120
cp controlled.py validate.py policy.py checkclock.py gold.json inputs.json queue16.json order run.sh "$p"
(cd "$src";sha256sum long/confidence120/bin/basalt long/shared120/wide/bin/basalt long/clock120/{*.py,*.json,order,run.sh})>lock
head -2 lock |cmp - <(sed -n '1p;3p' ../shared120/lock)
cp lock "$p"
