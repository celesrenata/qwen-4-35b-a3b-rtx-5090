#!/usr/bin/env bash
# Copy the mtbench tools and job scripts to esnixi (rsync, no --delete) and print the four gpuq submit commands. It runs none of them and
# writes no completion markers; read results with `gpuq status` and /var/lib/foxfire/crown/mtbench/runs/<control|crown>/<job>/result.json.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
HOST=root@192.168.133.3
D=/var/lib/foxfire/crown/mtbench
ssh $HOST "mkdir -p $D/tools $D/jobs $D/runs"
rsync -av --exclude __pycache__ "$HERE/../mtbench/" $HOST:$D/tools/
rsync -av "$HERE/job_mtbench_control.sh" "$HERE/job_mtbench_crown.sh" $HOST:$D/jobs/
cat <<EOF
Submit on esnixi, in this order (each run takes minutes; --cap 3600 is only a ceiling):
ssh $HOST gpuq submit mtbench-control-r1 $D/jobs/job_mtbench_control.sh --cap 3600
ssh $HOST gpuq submit mtbench-control-r2 $D/jobs/job_mtbench_control.sh --cap 3600
ssh $HOST gpuq submit mtbench-crown-r1 $D/jobs/job_mtbench_crown.sh --cap 3600
ssh $HOST gpuq submit mtbench-crown-r2 $D/jobs/job_mtbench_crown.sh --cap 3600
Read: ssh $HOST gpuq status
EOF
