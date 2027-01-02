set -euo pipefail
umask 077
unit=foxfire-candidate.service
restore=starfire-restore-s017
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
c=4
nvidia-smi -i 0 --query-gpu=timestamp,clocks.sm,clocks.mem,temperature.gpu,power.draw,clocks_event_reasons.active,clocks_event_reasons.hw_thermal_slowdown,clocks_event_reasons.sw_thermal_slowdown,utilization.gpu,memory.used --format=csv,noheader,nounits -l 1 > telemetry.csv &
sampler=$!
test "$SECONDS" -lt 400
systemctl is-active --quiet "$restore.timer"
echo "testing segments"
systemd-run --unit="$unit" --wait --pipe --collect --property=KillMode=control-group --property=RuntimeMaxSec=65 --property=LimitCORE=0 --property=PrivateTmp=yes --property=ProtectSystem=strict --setenv=LD_LIBRARY_PATH=/run/opengl-driver/lib --setenv=CUDA_VISIBLE_DEVICES=0 /nix/store/wmw3dd0r5z0dhwcc24zfv0fimvx1c04k-sf_segments  > segments.unitlog 2>&1 || { tail -8 segments.unitlog; exit 5; }
tail -2 segments.unitlog
grep -q 'differing: 0 of 52' segments.unitlog
grep -q '^PDL [1-9]' segments.unitlog
for stage in trace_off_4096 trace_on_4096 clean_a_4096 clean_b_4096 clean_b2_4096 clean_a2_4096; do
  depth=8
  if [[ "$stage" == native* ]]; then depth=0; fi
  leg=c${c}_$stage
  test "$SECONDS" -lt 540
  systemctl is-active --quiet "$restore.timer"
  free=$(nvidia-smi -i 0 --query-gpu=memory.free --format=csv,noheader,nounits)
  echo "$leg free=$free $(date -Is)"
  test "$free" -ge 22212
  engine=/nix/store/2nsqjnhmw76rjq12k3086baf6hdgk7ql-restricted
  if [[ "$stage" == trace* ]];then engine=/nix/store/aaw01fjs1cwm3x599y80a2a0zp32n5gk-counted;fi
  exp=sf_stream=4096
  extra=""
  case "$stage" in trace_on*|clean_b*) extra=sf_fuse=1;; esac
  audit=0
  read -ra argv <<< "$(sed -n '13s/^exec //p' "$launcher")"
  test "${argv[0]}" = "$inc/bin/basalt"
  argv[0]="$engine/bin/basalt"
  for i in "${!argv[@]}"; do case "${argv[i]}" in 8) argv[i]=$depth;; 18083) argv[i]=18598;; 262144) argv[i]=32768;; 262144x16) argv[i]=32768x$c;; 16) argv[i]=$c;; esac; done
  if [ -n "$extra" ]; then exp="$exp,$extra"; fi
  argv+=(--exp "$exp")
  envargs=(--setenv=HOME=/var/lib/foxfire/service-home --setenv=LD_LIBRARY_PATH=/run/opengl-driver/lib --setenv=CUDA_VISIBLE_DEVICES=0 --setenv=CUDA_MODULE_LOADING=LAZY)
  while read -r name; do envargs+=("--setenv=$name"); done < <(sed -n 's/^export \(BASALT_[A-Z0-9_]*=[0-9]*\)$/\1/p' "$launcher")
  test "${#envargs[@]}" = 11
  if [ "$audit" = 1 ]; then envargs+=(--setenv=BASALT_QWEN4_HC_SCRATCH_AUDIT=1); fi
  logfile=/var/lib/foxfire/service-home/.cache/basalt/f85fa468a7069528/engine.log
  begin=$(stat -c%s "$logfile")
  systemd-run --unit="$unit" --service-type=exec --collect --property=KillMode=control-group --property=KillSignal=SIGINT --property=TimeoutStopSec=15 --property=RuntimeMaxSec=330 --property=LimitCORE=0 --working-directory="$engine" "${envargs[@]}" "${argv[@]}"
  id=$(systemctl show -p InvocationID --value "$unit")
  test -n "$id"
  echo "invocation=$id"
  for attempt in $(seq 1 60); do
    systemctl is-active --quiet "$unit"
    if curl -sf --max-time 2 http://127.0.0.1:18598/health |grep -q '"loaded": true'; then break; fi
    sleep 1
  done
  python3 -I - "$engine" "$exp" "$c" "$depth" "$extra" <<'PY'
import sys,json,os,pathlib
expected=json.load(open('/nix/store/jw5gakqxsqm4qqbqhr4gc5c20g9z8brv-expected-argv.json'))[1:]
for k,v in [('--max-context','32768'),('--max-running',sys.argv[3]),('--slot-contexts','32768x'+sys.argv[3])]:expected[expected.index(k)+1]=v
expected[expected.index('--spec')+1]=sys.argv[4]
found=[]
for pid in open('/sys/fs/cgroup/system.slice/foxfire-candidate.service/cgroup.procs').read().split():
    if os.path.samefile('/proc/'+pid+'/exe',sys.argv[1]+'/bin/basalt'):
        a=pathlib.Path('/proc/'+pid+'/cmdline').read_bytes().decode().rstrip(chr(0)).split(chr(0))[1:]
        if sys.argv[2]:
            k=a.index('--exp')
            assert a[k+1]==sys.argv[2]
            del a[k:k+2]
        assert sys.argv[2]=='sf_stream=4096'+(','+sys.argv[5] if sys.argv[5] else '')
        assert a==expected, 'launch flags mismatch'
        found.append(pid)
assert len(found)==1
print('verified process',found[0])
PY
  timeout 225 python3 -I /nix/store/kpl0b3aqbcvrjxrjjyva38x41qacl3yl-replay.py "$c" "$leg" /nix/store/h0lk44xxvm9pbjqwxg2mbym9hrfgwkxf-tasks.json > "$leg.jsonl"
  test "$(wc -l < "$leg.jsonl")" = 12
  systemctl stop "$unit"
  journalctl _SYSTEMD_INVOCATION_ID="$id" --no-pager -o cat > "$leg.log"
  if grep -Eiq 'out of memory|CUDA error|cudaError|silent eviction|B07 .*fits=no' "$leg.log"; then echo "safety stop"; exit 3; fi
  tail -c +$((begin+1)) "$logfile" |grep -E 'SF |SF17 ' > "$leg.plan"
  grep -q "SF plan threshold=${stage##*_} " "$leg.plan"
  grep -q 'SF chunk' "$leg.plan"
  python3 -I - "$leg.jsonl" /nix/store/l7iyrxifwik27wpi9srjy09nhd9p89iy-expected.json <<'PY'
import sys,json
a=[json.loads(l) for l in open(sys.argv[1])]
b=json.load(open(sys.argv[2]))
assert len(a)==len(b)==12
for i,r in enumerate(a):
 assert r['i']==i and r['finish']=='length' and r['tokens']==b[i], (sys.argv[1],i,'token drift')
PY
  if [[ "$stage" == trace* ]]; then
    cat "$leg.log" "$leg.plan" | grep 'SF17 ' > "$leg.hits"
    grep -q 'N=2048 group=16 B=8' "$leg.hits"
    if [[ "$stage" == trace_on* ]]; then grep -q 'fuse=1 ' "$leg.hits"; else ! grep -q 'fuse=1 ' "$leg.hits" || exit 7; fi
  fi
  python3 -I - "$leg.plan" <<'PYPLAN'
import sys,re
s=open(sys.argv[1]).read()
assert 'threshold=4096 fraction=0.5500 swaps=55' in s
a=re.findall(r'T=([0-9]+) start=0 ring=33 src=1 all=([01]) map=2f2e7a964d6c6c5d missing=0',s)
assert len(a)==12 and all(int(v)==(int(t)>=4096) for t,v in a)
PYPLAN
  echo "captured $leg"
  sleep 2
done
echo pass > verdict

