#!/run/current-system/sw/bin/bash
# NW-01 queue gate, runs on esnixi as a transient unit (nw01-gate). It never holds or requests /run/foxfire-gpu.lock while it waits
# (only a non-blocking `flock -n` probe), so it cannot reorder the integrated qualification, the revised gate or the serving-path
# sessions. It starts the window only after the GPU has been quiet for QUIET seconds in a row:
#   - the integrated Inkling chain (chain.log) says "chain done" and no foxfire-* / integ-* unit is active,
#   - no process waits on or holds the lock, and a non-blocking probe of the lock succeeds,
#   - inkling2-rtx is active with the expected ExecStart identity.
# Cancel with: touch /var/lib/foxfire/nw01/HOLD   (the gate then exits without starting anything).
# Usage: gate_nw01.sh NAME CAP QUIET_SECONDS MAX_WAIT_SECONDS
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
NAME=$1; CAP=$2; QUIET=${3:-2700}; MAXW=${4:-172800}
G=$S/gate-$NAME.log; mkdir -p $S
log(){ echo "$(date -Is) $*" >> $G; }
ident(){ systemctl show inkling2-rtx -p ExecStart --value 2>/dev/null | grep -oE 'argv\[\]=[^;]*' | head -1 | sha256sum | cut -c1-16; }
quiet_now(){
  [ ! -e $S/HOLD ] || return 2
  tail -1 /root/integ/ink/out/chain.log 2>/dev/null | grep -q "chain done" || { Q_WHY="inkcmp chain not done"; return 1; }
  if systemctl list-units --state=active --no-legend "foxfire-*" "integ-*" 2>/dev/null | grep -v "foxfire-nw01" | grep -q .; then Q_WHY="active foxfire/integ unit"; return 1; fi
  if pgrep -f "flock .*foxfire-gpu.lock" | grep -qv "^$$\$"; then Q_WHY="process on the lock"; return 1; fi
  flock -n /run/foxfire-gpu.lock true || { Q_WHY="lock held"; return 1; }
  [ "$(systemctl is-active inkling2-rtx)" = active ] && [ "$(ident)" = $IDENT ] || { Q_WHY="inkling not healthy"; return 1; }
  return 0
}
log "gate start name=$NAME cap=$CAP quiet=${QUIET}s max_wait=${MAXW}s"
T0=$(date +%s); QS=0
while :; do
  quiet_now; rc=$?
  [ $rc = 2 ] && { log "HOLD present: exiting without starting"; exit 4; }
  NOW=$(date +%s)
  if [ $rc = 0 ]; then [ $QS = 0 ] && { QS=$NOW; log "quiet since $(date -Is -d @$QS)"; }
    if [ $((NOW-QS)) -ge $QUIET ]; then break; fi
  else [ $QS != 0 ] && log "quiet interrupted: $Q_WHY"; QS=0; fi
  [ $((NOW-T0)) -ge $MAXW ] && { log "max wait reached: exiting without starting"; exit 5; }
  sleep 30
done
log "quiet for ${QUIET}s: starting window (queueing on the lock)"
exec /run/current-system/sw/bin/flock /run/foxfire-gpu.lock /run/current-system/sw/bin/bash $S/scripts/session_nw01.sh $NAME $CAP bash $S/scripts/payload_nw01.sh
