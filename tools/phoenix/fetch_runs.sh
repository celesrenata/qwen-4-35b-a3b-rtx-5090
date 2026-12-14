#!/usr/bin/env bash
# fetch corpus run dirs from esnixi into /tmp/phxraw/a01/a2/<LABEL>: fetch_runs.sh LABEL=ENGSEL-TAG-RUN ...  (newest job dir of that run)
for kv in "$@"; do L=${kv%%=*}; D=${kv#*=}; d=$(ssh root@192.168.133.3 "ls -d /var/lib/foxfire/phoenix/runs/corpus-$D/*/ | tail -1"); mkdir -p /tmp/phxraw/a01/a2/$L; rsync -a root@192.168.133.3:$d /tmp/phxraw/a01/a2/$L/; done
