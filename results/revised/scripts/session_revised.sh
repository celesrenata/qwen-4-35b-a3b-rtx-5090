#!/run/current-system/sw/bin/bash
# One revised GPU session on esnixi (root), started by launch_revised.sh as
#   systemd-run --unit=NAME --collect flock /run/foxfire-gpu.lock bash session_revised.sh NAME CAP_SECONDS PAYLOAD [args...]
# Stops inkling2-rtx, arms a transient deadman running restore_revised.sh, runs PAYLOAD under timeout CAP, restores,
# verifies (active, ExecStart identity d1d79869788401f4, /v1/models on 18081, 575 W cap).
# Payloads (same sessions, combined A + B): payload_a.sh = R0 determinism first, R0 vs R0M-KV on INTEGRATED likelihood
# (independent text, secondary continuations, full-vocab sample), coding + toolcall runs with deterministic repeat, invariants;
# payload_b.sh = serving cells (serving/run_cells.py) + nsys_pair.sh. Payload scripts stage results/revised/corpus per corpus-manifest.json.
export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
NAME=$1; CAP=${2:-5400}; shift 2
S=/var/lib/foxfire/revised; mkdir -p $S/$NAME; L=$S/$NAME/session.log; R=$S/restore_revised.sh
log(){ echo "$1 $(date -Is)" | tee -a $L; }
ident(){ systemctl show inkling2-rtx -p ExecStart --value 2>/dev/null | grep -oE 'argv\[\]=[^;]*' | head -1 | sha256sum | cut -c1-16; }
[ "$(ident)" = d1d79869788401f4 ] || { log "ABORT before stop: ExecStart identity $(ident)"; exit 2; }
[ "$(systemctl is-active inkling2-rtx)" = active ] || { log "ABORT: inkling2-rtx not active"; exit 2; }
nvidia-smi --query-gpu=power.limit --format=csv,noheader,nounits | cut -d. -f1 > $S/orig-pl
log "session-start $NAME cap=$CAP pl=$(cat $S/orig-pl)"
systemd-run --quiet --unit=revised-deadman-$NAME-$$ --on-active=$((CAP+300))s /run/current-system/sw/bin/bash $R deadman
log "deadman armed for $((CAP+300))s"
systemctl stop inkling2-rtx; sleep 8
FREE=$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits | head -1); echo "free_vram_after_stop_mib=$FREE" >> $L
[ "${FREE:-0}" -ge 1024 ] || log "WARNING free VRAM $FREE < 1024"
start=$(date +%s)
timeout -k 30 $CAP bash -c 'exec -a revised-session-payload "$@"' x "$@" > $S/$NAME/payload.log 2>&1; rc=$?
log "payload rc=$rc elapsed=$(( $(date +%s)-start ))s"
bash $R session-end; sleep 20
systemctl stop revised-deadman-$NAME-$$.timer 2>/dev/null
for i in $(seq 1 30); do curl -sf localhost:18081/v1/models >/dev/null && break; sleep 5; done
{ echo "is_active=$(systemctl is-active inkling2-rtx)"; echo "exec_identity=$(ident)"; echo "mainpid=$(systemctl show inkling2-rtx -p MainPID --value)"
  echo "models=$(curl -s localhost:18081/v1/models | head -c 200)"; echo "power_limit=$(nvidia-smi --query-gpu=power.limit --format=csv,noheader)"
  echo "vram_free_mib=$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits | head -1)"; } > $S/$NAME/restore-verify.txt
cat $S/$NAME/restore-verify.txt >> $L
if [ "$(systemctl is-active inkling2-rtx)" = active ] && [ "$(ident)" = d1d79869788401f4 ] && grep -q '^power_limit=575' $S/$NAME/restore-verify.txt; then log "RESTORED-OK"; else log "RESTORE-FAILED"; exit 3; fi
exit $rc
