#!/bin/bash
# Pull a finished run directory's small artifacts from esnixi, grade them on the Mac (tools/crown/ktop/grade.py) and write results.json. Usage: collect.sh RUN_NAME [OUT_DIR]
# RUN_NAME is the directory under /var/lib/foxfire/crown/ktop (run-<job id>). Pack-sized files are never copied; engine.log, server logs, responses and rows are.
set -e
RUN=$1; OUT=${2:-.agents/tasks/crown-ktop/results/ktop}/$RUN; mkdir -p $OUT
rsync -a --prune-empty-dirs -e "ssh -o ConnectTimeout=30" \
  --include='*/' --include='*.json' --include='*.jsonl' --include='*.txt' --include='*.out' --include='*.stdout' --include='*.err' --include='*.log' --include='*.verdict' --include='*.detail' --include='*.sha256' --include='*.diff' \
  --exclude='*' root@192.168.133.3:/var/lib/foxfire/crown/ktop/$RUN/ $OUT/
python3 tools/crown/ktop/grade.py $OUT --out $OUT/graded.json
python3 tools/crown/ktop/aggregate.py $OUT --out $OUT/results.json --graded $OUT/graded.json ${MERGE:+--merge $MERGE}
echo "results: $OUT/results.json"
