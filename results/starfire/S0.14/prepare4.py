from pathlib import Path as P
import json,sys,subprocess
def add(p):return subprocess.check_output(['nix-store','--add',str(p)],text=True).strip()
label=sys.argv[1]
run=P(label);run.mkdir()
def write(name,s):
 p=run/name;p.write_text(s);return add(p)
arm,verify,job=[P('s014/'+n+'.sh').read_text().replace('s014',label) for n in ('arm','verify','job')]
refs=[json.loads(l)['tokens'] for l in P('s014/data/c4_spec_a_4096.jsonl').read_text().splitlines()]
ref=write('expected.json',json.dumps(refs))
exp=P('expfixed.path').read_text().strip()
tests=''
for n,args in [('dense_conv_norm_parity',''),('hc_fused_parity','20 1 8 --check-only --stress 200'),('qsa_topk_parity','--both-budgets'),('qsa_topk_parity','--selftest'),('qsa_topk_active_parity',''),('qsa_two_pass_parity','--selftest'),('qsa_seg_parity','20')]:
 path=P(n+'.path').read_text().strip()
 assert P(path).is_file() and path.startswith('/nix/store/')
 name=n+args.split(' ')[0]
 tests+=f'''test "$SECONDS" -lt 400
systemctl is-active --quiet "$restore.timer"
echo "testing {name}"
systemd-run --unit="$unit" --wait --pipe --collect --property=KillMode=control-group --property=RuntimeMaxSec=65 --property=LimitCORE=0 --property=PrivateTmp=yes --property=ProtectSystem=strict --setenv=LD_LIBRARY_PATH=/run/opengl-driver/lib --setenv=CUDA_VISIBLE_DEVICES=0 {path} {args} > {name}.unitlog 2>&1 || {{ tail -8 {name}.unitlog; exit 5; }}
tail -2 {name}.unitlog
'''
a=job.index('for stage in')
b=job.index('; do',a)
job=job[:a]+'for stage in spec_diag_4096 spec_off_4096 spec_fuse_4096 spec_route_4096 spec_route2_4096 spec_fuse2_4096 spec_off2_4096 spec_diag2_4096'+job[b:]
job=job.replace('  audit=0','''  extra=""
  if [[ "$stage" != spec_diag* ]]; then engine='''+exp+'''; fi
  case "$stage" in spec_route*) extra=sf_route=1;; spec_fuse*) extra=sf_fuse=1;; esac
  audit=0''').replace('  envargs=(','''  if [ -n "$extra" ]; then argv+=(--exp "$extra"); fi
  envargs=(''').replace('"$depth" <<','"$depth" "$extra" <<').replace("        assert a==expected",'''        if sys.argv[5]:expected.extend(['--exp',sys.argv[5]])
        assert a==expected''')
job=job.replace('  echo "captured', '''  python3 -I - "$leg.jsonl" '''+ref+''' <<'PY'
import sys,json
a=[json.loads(l) for l in open(sys.argv[1])]
b=json.load(open(sys.argv[2]))
assert len(a)==len(b)==12
for i,r in enumerate(a):
 assert r['i']==i and r['finish']=='length' and r['tokens']==b[i], (sys.argv[1],i,'token drift')
PY
  echo "captured''')
job=job.replace('  if [ -n "$exp" ]; then argv+=(--exp "$exp"); fi','  if [ -n "$extra" ]; then exp="$exp,$extra"; fi').replace('  if [ -n "$extra" ]; then argv+=(--exp "$extra"); fi','  argv+=(--exp "$exp")').replace("        if sys.argv[5]:expected.extend(['--exp',sys.argv[5]])", """        assert sys.argv[2]=='sf_stream=4096'+(','+sys.argv[5] if sys.argv[5] else '')""")
for name,s in [('verify.sh',verify),('arm.sh',arm),('job.sh',job)]:
 print(write(name,s),end=' ')
 subprocess.run(['bash','-n',run/name],check=True)
print()
