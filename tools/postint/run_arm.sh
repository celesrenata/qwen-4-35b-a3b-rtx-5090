#!/usr/bin/env bash
# One matched arm: a fresh server (one boot) under the sustained six-agent coding loop of tools/wildfire/agent_load.py (F-06 mix: graded 8K coding/tool/structured tasks + novel_code,
# seed 20260101, 30 s warmup / 240 s measure / 30 s drain, 16,384 context, NVFP4 KV, --max-running 6), with host-side scheduler events and the proposal log.
#   run_arm.sh TAG ENGINE_DIR AGENTS SPEC DRAFTER|- "EXTRA SERVER ARGS"|- [EVENT_CATEGORIES]
# Needs OUT (session directory). POSTINT_ENV overrides the env file; DRY_RUN=1 prints the server command and the files it would write and runs nothing.
# Categories default to iter,rows,graph,sync,kpath (host only, non-perturbing). `expert` is perturbing: only the rows-per-expert arms use it, never a throughput arm.
set -u
TAG=${1:?tag}; ENG=${2:?engine dir}; N=${3:?agents}; SPEC=${4:?spec}; DR=${5:--}; EXTRA=${6:--}; CATS=${7:-iter,rows,graph,sync,kpath}
. "${POSTINT_ENV:-/root/integ/tools/postint/env.sh}" || exit 1
O=${OUT:?OUT}/$TAG
SRV="$ENG/bin/basalt serve $KVP --python $PY --port $PORT --max-context 16384 --max-running 6 --spec $SPEC --kv nvfp4 --greedy --gpu 0 --vram-reserve-mib 1024"
[ "$DR" != - ] && SRV="$SRV --drafter $DR"
[ "$DR" = mtp ] && [ "${MTPW:-0}" != 0 ] && SRV="$SRV --mtp-window $MTPW"
[ "$EXTRA" != - ] && SRV="$SRV $EXTRA"
export BASALT_QWEN4_SCHED_EVENTS=$O/events.jsonl BASALT_QWEN4_SCHED_CATEGORIES=$CATS BASALT_QWEN4_PROPOSAL_LOG=$O/proposals.jsonl
LOAD="$PY $T/wildfire/agent_load.py --base-url $U --out $O --agents $N --seed 20260101 --warmup 30 --measure 240 --drain 30"
if [ "${DRY_RUN:-0}" = 1 ]; then echo "ARM $TAG"; echo "  env: SCHED_EVENTS=$O/events.jsonl CATEGORIES=$CATS PROPOSAL_LOG=$O/proposals.jsonl"; echo "  run: $LOAD -- $SRV"; exit 0; fi
mkdir -p "$O"; echo "$SRV" > "$O/server-cmd.txt"
nvidia-smi --query-gpu=timestamp,memory.used,memory.free --format=csv,noheader,nounits -lms 500 -i 0 > "$O/smi.csv" 2>/dev/null & SMI=$!
$LOAD -- $SRV; rc=$?
kill $SMI 2>/dev/null
EL=$(grep -ho 'engine log: [^ ]*' "$O/server.stdout" 2>/dev/null | head -1 | cut -d' ' -f3); [ -n "$EL" ] && [ -f "$EL" ] && cp "$EL" "$O/engine.log"
if [ "$CATS" = "${CATS/expert/}" ]; then
  [ -s "$O/proposals.jsonl" ] && $PY $P2/ctpvms.py --events "$O/events.jsonl" --proposals "$O/proposals.jsonl" --json "$O/ctpvms.json" >/dev/null
  $PY $P2/mech_verdict.py --events "$O/events.jsonl" ${EL:+--engine-log "$O/engine.log"} --json "$O/mech.json" >/dev/null
else
  $PY $P2/rpe_analyze.py "$O/events.jsonl" --json "$O/rpe.json" >/dev/null
fi
exit $rc
