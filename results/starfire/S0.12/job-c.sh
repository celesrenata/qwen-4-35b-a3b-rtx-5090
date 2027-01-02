set -euo pipefail
umask 077
unit=foxfire-candidate.service
restore=starfire-restore-s012c
function restore_incumbent() {
  rc=$?
  trap - EXIT
  set +e
  if [ -n "${sampler:-}" ]; then kill -TERM "$sampler" 2>/dev/null || true; fi
  echo "restoring rc=$rc $(date -Is)"
  systemctl start "$restore.service"
  result=$?
  if [ "$result" -eq 0 ] && systemctl is-active --quiet foxfire-qwen4 && grep -q '"verdict": "RESTORED"' /run/$restore/verdict.json; then
    systemctl stop "$restore.timer"
    echo verified-restoration
  else
    echo restoration-needs-attention
    exit 4
  fi
  exit "$rc"
}
trap restore_incumbent EXIT
systemctl is-active --quiet "$restore.timer"
test "$(systemctl show -p ActiveState --value foxfire-qwen4)" = inactive
inc=/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2
cand=/nix/store/fa5y69853qbavmswsir4jvh9cy9ld794-basalt-qwen4-starfire-screening-0.7.2
launcher=/nix/store/bvr7wrz13m7zgbyqm2ax24g4sn4nzci7-foxfire-qwen4-run
nvidia-smi -i 0 --query-gpu=timestamp,clocks.sm,clocks.mem,temperature.gpu,power.draw,clocks_event_reasons.active,clocks_event_reasons.hw_thermal_slowdown,clocks_event_reasons.sw_thermal_slowdown,utilization.gpu,memory.used --format=csv,noheader,nounits -l 1 > telemetry.csv &
sampler=$!
sleep 2
kill -0 "$sampler"
for c in 1 4; do
for stage in incumbent_a S1_a S3_a S3_b S1_b incumbent_b; do
  leg=c${c}_$stage
  test "$SECONDS" -lt 2900
  systemctl is-active --quiet "$restore.timer"
  free=$(nvidia-smi -i 0 --query-gpu=memory.free --format=csv,noheader,nounits)
  echo "$leg free=$free $(date -Is)"
  test "$free" -ge 22212
  engine=$cand
  exp=""
  audit=0
  case "${stage%_*}" in
    incumbent) engine=$inc;;
    S1) exp=gdn_rec_narrow=1;;
    S3) exp=gu_lowm40=1;;
    B07) audit=1;;
    B10) exp=hc_dup_report=1;;
  esac
  read -ra argv <<< "$(sed -n '13s/^exec //p' "$launcher")"
  test "${argv[0]}" = "$inc/bin/basalt"
  argv[0]="$engine/bin/basalt"
  for i in "${!argv[@]}"; do case "${argv[i]}" in 18083) argv[i]=18598;; 262144) argv[i]=32768;; 262144x16) argv[i]=32768x$c;; 16) argv[i]=$c;; esac; done
  if [ -n "$exp" ]; then argv+=(--exp "$exp"); fi
  envargs=(--setenv=HOME=/var/lib/foxfire/service-home --setenv=LD_LIBRARY_PATH=/run/opengl-driver/lib --setenv=CUDA_VISIBLE_DEVICES=0 --setenv=CUDA_MODULE_LOADING=LAZY)
  while read -r name; do envargs+=("--setenv=$name"); done < <(sed -n 's/^export \(BASALT_[A-Z0-9_]*=[0-9]*\)$/\1/p' "$launcher")
  test "${#envargs[@]}" = 11
  if [ "$audit" = 1 ]; then envargs+=(--setenv=BASALT_QWEN4_HC_SCRATCH_AUDIT=1); fi
  systemd-run --unit="$unit" --service-type=exec --collect --property=KillMode=control-group --property=KillSignal=SIGINT --property=TimeoutStopSec=15 --property=RuntimeMaxSec=330 --property=LimitCORE=0 --working-directory="$engine" "${envargs[@]}" "${argv[@]}"
  id=$(systemctl show -p InvocationID --value "$unit")
  test -n "$id"
  echo "invocation=$id"
  for attempt in $(seq 1 60); do
    systemctl is-active --quiet "$unit"
    if curl -sf --max-time 2 http://127.0.0.1:18598/health |grep -q '"loaded": true'; then break; fi
    sleep 1
  done
  python3 -I - "$engine" "$exp" "$c" <<'PY'
import sys,json,os,pathlib
expected=json.load(open('/nix/store/jw5gakqxsqm4qqbqhr4gc5c20g9z8brv-expected-argv.json'))[1:]
for k,v in [('--max-context','32768'),('--max-running',sys.argv[3]),('--slot-contexts','32768x'+sys.argv[3])]:expected[expected.index(k)+1]=v
found=[]
for pid in open('/sys/fs/cgroup/system.slice/foxfire-candidate.service/cgroup.procs').read().split():
    if os.path.samefile('/proc/'+pid+'/exe',sys.argv[1]+'/bin/basalt'):
        a=pathlib.Path('/proc/'+pid+'/cmdline').read_bytes().decode().rstrip(chr(0)).split(chr(0))[1:]
        if sys.argv[2]:
            k=a.index('--exp')
            assert a[k+1]==sys.argv[2]
            del a[k:k+2]
        assert a==expected, 'launch flags mismatch'
        found.append(pid)
assert len(found)==1
print('verified process',found[0])
PY
  echo "$leg begin $(date -Is)" >> timing
  timeout 225 python3 -I /nix/store/pmcjykv1ldrdys94aif2qgyhdm817jbc-perf-repeat.py "$c" "$leg" /nix/store/h0lk44xxvm9pbjqwxg2mbym9hrfgwkxf-tasks.json > "$leg.jsonl"
  echo "$leg end $(date -Is)" >> timing
  kill -0 "$sampler"
  test "$(wc -l < "$leg.jsonl")" = 24
  systemctl stop "$unit"
  python3 -I - "c${c}_incumbent_a.jsonl" "$leg.jsonl" <<'PY'
import json,sys,statistics
a,b=([json.loads(l) for l in open(p)] for p in sys.argv[1:])
bad=[(x['i'],x['length']) for x,y in zip(a,b) if any(x[k]!=y[k] for k in ['i','length','prompt','count','finish','sha'])]
print("mismatches",bad,flush=True)
if bad:sys.exit(3)
PY
  journalctl _SYSTEMD_INVOCATION_ID="$id" --no-pager -o cat > "$leg.log"
  if grep -Eiq 'out of memory|CUDA error|cudaError|silent eviction|B07 .*fits=no' "$leg.log"; then echo "safety stop"; exit 3; fi
  echo "matched $leg"
  sleep 2
done
done
echo pass > verdict

