#!/run/current-system/sw/bin/bash
# One NW-01 GPU window on esnixi (root), started by launch_nw01.sh as
#   systemd-run --unit=foxfire-nw01-NAME --collect flock /run/foxfire-gpu.lock bash session_nw01.sh NAME CAP PAYLOAD...
# Order: pre-checks (engine and pack hashes, Inkling identity) BEFORE anything is stopped; deadman armed before the stop;
# payload under timeout; restore; independent verification (service, identity, API, GPU ownership, power limit); then the
# completion marker, written atomically, only when restoration verified (scientific pass or fail does not matter).
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
NAME=$1; CAP=${2:-3600}; shift 2
W=$S/$NAME; mkdir -p $W; L=$W/session.log; R=$S/restore_nw01.sh
log(){ echo "$1 $(date -Is)" | tee -a $L; }
ident(){ systemctl show inkling2-rtx -p ExecStart --value 2>/dev/null | grep -oE 'argv\[\]=[^;]*' | head -1 | sha256sum | cut -c1-16; }
dsha(){ dd if="$1" bs=16M iflag=direct status=none | sha256sum | cut -d' ' -f1; }
marker(){ printf '%s\n' "$2" > "$1.tmp.$$" && sync "$1.tmp.$$" 2>/dev/null; mv -f "$1.tmp.$$" "$1"; }   # atomic: temp in the same directory, then rename
[ "$(ident)" = $IDENT ] || { log "ABORT before stop: ExecStart identity $(ident)"; exit 2; }
[ "$(systemctl is-active inkling2-rtx)" = active ] || { log "ABORT: inkling2-rtx not active"; exit 2; }
B=$(sha256sum $ENGINE/bin/basalt | cut -d' ' -f1); echo "engine_bin_sha256=$B" >> $L
[ "$B" = $ENGINE_BIN_SHA256 ] || { log "ABORT: engine binary sha256 differs"; exit 2; }
H1=$(dsha $KVP); H2=$(dsha $MTP); echo "kv_sha256=$H1" >> $L; echo "mtp_sha256=$H2" >> $L
if [ "$H1" != $KV_SHA256 ] || [ "$H2" != $MTP_SHA256 ]; then log "ABORT: pack hash mismatch"; exit 2; fi
nvidia-smi --query-gpu=power.limit --format=csv,noheader,nounits | cut -d. -f1 > $S/orig-pl
log "session-start $NAME cap=$CAP pl=$(cat $S/orig-pl) (hashes verified)"
systemd-run --quiet --unit=nw01-deadman-$NAME-$$ --on-active=$((CAP+300))s /run/current-system/sw/bin/bash $R deadman
log "deadman armed for $((CAP+300))s"
T_STOP=$(date +%s); systemctl stop inkling2-rtx; sleep 8
FREE=$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits | head -1); echo "free_vram_after_stop_mib=$FREE" >> $L
[ "${FREE:-0}" -ge 1024 ] || log "WARNING free VRAM $FREE < 1024"
start=$(date +%s); export NW_SESSION=$NAME
timeout -k 30 $CAP bash -c 'exec -a nw01-session-payload "$@"' x "$@" > $W/payload.log 2>&1; rc=$?
log "payload rc=$rc elapsed=$(( $(date +%s)-start ))s"
bash $R session-end; sleep 20
systemctl stop nw01-deadman-$NAME-$$.timer 2>/dev/null
for i in $(seq 1 36); do curl -sf localhost:18081/v1/models >/dev/null && break; sleep 5; done
T_BACK=$(date +%s)
MP=$(systemctl show inkling2-rtx -p MainPID --value)
OWN_OK=1; for p in $(nvidia-smi --query-compute-apps=pid --format=csv,noheader | tr -d ' '); do grep -q inkling2-rtx.service /proc/$p/cgroup 2>/dev/null || OWN_OK=0; done
{ echo "is_active=$(systemctl is-active inkling2-rtx)"; echo "exec_identity=$(ident)"; echo "mainpid=$MP"
  echo "models=$(curl -s localhost:18081/v1/models | head -c 200)"; echo "power_limit=$(nvidia-smi --query-gpu=power.limit --format=csv,noheader)"
  echo "gpu_compute_pids=$(nvidia-smi --query-compute-apps=pid --format=csv,noheader | tr '\n' ' ')"; echo "gpu_pids_all_inkling=$OWN_OK"
  echo "no_nw01_processes=$(pgrep -f 'bin/basalt.*(r0mkv-mtp1207|kaushikvira-3d7ac372)|nw01-session-payload' | wc -l)"
  echo "vram_free_mib=$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits | head -1)"; echo "outage_seconds=$((T_BACK-T_STOP))"; } > $W/restore-verify.txt
cat $W/restore-verify.txt >> $L
if [ "$(systemctl is-active inkling2-rtx)" = active ] && [ "$(ident)" = $IDENT ] && grep -q '^power_limit=575' $W/restore-verify.txt \
   && grep -q '"object"' <<<"$(curl -s localhost:18081/v1/models)" && [ "$OWN_OK" = 1 ] && grep -q '^no_nw01_processes=0' $W/restore-verify.txt; then
  log "RESTORED-OK"
  V=$(python3 -c "import json;print(json.load(open('$W/result/smoke-result.json')).get('verdict','NO-VERDICT'))" 2>/dev/null)
  marker $W/gpu-done.json "{\"status\":\"complete\",\"restored_verified\":true,\"payload_rc\":$rc,\"scientific_verdict\":\"${V:-NO-RESULT}\",\"finished_utc\":\"$(date -u +%FT%TZ)\",\"outage_seconds\":$((T_BACK-T_STOP))}"
  exit 0
fi
log "RESTORE-FAILED"; marker $W/gpu-restore-failed.json "{\"status\":\"restore-failed\",\"finished_utc\":\"$(date -u +%FT%TZ)\"}"; exit 3
