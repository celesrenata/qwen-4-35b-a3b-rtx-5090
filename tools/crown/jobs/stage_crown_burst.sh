#!/bin/bash
# Stage the FEAT-003 burst tools on esnixi (rsync, no --delete): usage stage_crown_burst.sh QDIR [JOBSCRIPT...]
# tools -> /var/lib/foxfire/crown/up3/jobs/burst/{short_burst.py,identity_guard.py,mtbench/}; the given job scripts -> /var/lib/foxfire/crown/up3/jobs/
set -e
Q=$1; shift
H=root@192.168.133.3; J=/var/lib/foxfire/crown/up3/jobs
ssh $H "mkdir -p $J/burst/mtbench"
rsync -a $Q/tools/crown/short_burst.py $Q/tools/crown/fold_probe.py $Q/tools/crown/identity_guard.py $H:$J/burst/
rsync -a --exclude __pycache__ --exclude 'test_*.py' $Q/tools/crown/mtbench/ $H:$J/burst/mtbench/
for s in "$@"; do rsync -a $Q/tools/crown/jobs/$s $H:$J/; done
ssh $H "ls -l $J/burst $J/*.sh | head -30"
