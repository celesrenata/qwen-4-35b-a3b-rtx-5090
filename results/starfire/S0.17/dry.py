from pathlib import Path as P
import sys,subprocess,re
label=sys.argv[1]
assert re.fullmatch('s017[a-z]?',label)
run=P('dry')/label
run.mkdir()
old=P('../S0.14/s015c')
def pin(name,s):
 f=run/name;f.write_text(s)
 subprocess.run(['bash','-n',f],check=True)
 return subprocess.check_output(['nix-store','--add',str(f)],text=True).strip()
def pkg(name):
 p=P('../S0.14/'+{'restricted':'diagnostic','counted':'expfixed','segments':'native'}[name]+'.path').read_text().strip()
 assert p.startswith('/nix/store/') and P(p).exists()
 return p
def prior(n):return (old/n).read_text().replace('s015c',label)
paths=[pin(n,prior(n)) for n in ('verify.sh','arm.sh')]
job=prior('job.sh')
u=P('../S0.14/s016/job.sh').read_text()
unit=u[u.index('test "$SECONDS"'):u.index('echo pass > verdict')]
unit=re.sub('/nix/store/[^ ]+-actual_draft_parity',pkg('segments'),unit).replace('actual_draft_parity','segments')
unit+='''grep -q 'differing: 0 of 52' segments.unitlog
grep -q '^PDL [1-9]' segments.unitlog
'''
i=job.index('for stage in')
j=job.index('; do',i)
job=job[:i]+unit+'for stage in trace_off_4096 trace_on_4096 clean_a_4096 clean_b_4096 clean_b2_4096 clean_a2_4096'+job[j:]
i=job.index('  engine=/')
j=job.index('  audit=0',i)
job=job[:i]+'''  engine='''+pkg('restricted')+'''
  if [[ "$stage" == trace* ]];then engine='''+pkg('counted')+''';fi
  exp=sf_stream=4096
  extra=""
  case "$stage" in trace_on*|clean_b*) extra=sf_fuse=1;; esac
'''+job[j:]
job=job.replace("grep 'SF '","grep -E 'SF |SF17 '")
job=job.replace('  echo "captured', '''  if [[ "$stage" == trace* ]]; then
    cat "$leg.log" "$leg.plan" | grep 'SF17 ' > "$leg.hits"
    grep -q 'N=2048 group=16 B=8' "$leg.hits"
    if [[ "$stage" == trace_on* ]]; then grep -q 'fuse=1 ' "$leg.hits"; else ! grep -q 'fuse=1 ' "$leg.hits" || exit 7; fi
  fi
  echo "captured''')
job=job.replace('  echo "captured', '''  python3 -I - "$leg.plan" <<'PYPLAN'
import sys,re
s=open(sys.argv[1]).read()
assert 'threshold=4096 fraction=0.5500 swaps=55' in s
a=re.findall(r'T=([0-9]+) start=0 ring=33 src=1 all=([01]) map=2f2e7a964d6c6c5d missing=0',s)
assert len(a)==12 and all(int(v)==(int(t)>=4096) for t,v in a)
PYPLAN
  echo "captured''')
for f in re.findall(r'/nix/store/[a-z0-9-]+(?:\.[a-z0-9]+)?',job):
 if 'starfire-screening' not in f:assert P(f).exists(),f
paths.append(pin('job.sh',job))
print(' '.join(paths))

