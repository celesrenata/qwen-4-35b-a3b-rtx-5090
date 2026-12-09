#!/bin/sh
# usage: a01_collect.sh RUN ARM...   fetch the arm directories from esnixi and grade/account them (Mac, CPU)
cd "$(dirname "$0")/../.." || exit 1
RUN=$1; shift
R=${RAWDIR:-.agents/tasks/ascend/raw}
BASE=${BASE:-/var/lib/foxfire/ascend/a01}
mkdir -p $R/a01/$RUN
mkdir -p $R; [ -e $R/work ] || ln -sfn "$PWD/.agents/tasks/foxfire-integrated/raw/inkling-compare/work" $R/work
for A in "$@"; do
  n=0; until rsync -a -e "ssh -o ConnectTimeout=20" root@192.168.133.3:$BASE/$RUN/$A $R/a01/$RUN/; do n=$((n+1)); [ $n -ge 6 ] && exit 1; sleep 10; done
  PYTHONPATH=$PWD/tools/wildfire PYTHONDONTWRITEBYTECODE=1 python3 .worktrees/phoenix/tools/integrated/inkcmp/analyze.py --raw $R --arms "$A=a01/$RUN/$A" --out $R/a01/$RUN/analysis-$A.json 2>&1 | tail -1 | cut -c1-300
done
