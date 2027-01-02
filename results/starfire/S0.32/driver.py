from pathlib import Path
import os,sys,json,subprocess as sp,time,collections,re
def read(name):
 return [json.loads(l) for l in Path(name+'.jsonl').read_text().splitlines()]
def check(x,y):
 assert len(x)==len(y)
 for a,b in zip(x,y):
  assert a['prompt_hash']==b['prompt_hash']
 return sum(t==w for a,b in zip(x,y) for t,w in zip(a['ids'],b['ids']))
def run(name,policy,k,c,phase):
 env=os.environ.copy()
 if policy!='stock':
  env.update(SF31_WARM=Path('heat4.txt').read_text().strip(),SF31_RANK='1',SF31_RECLAIM='1',SF32_ADAPT=str(policy))
  if phase=='probe':env['SF32_TRACE']='1'
 # Completed cases survive interrupted campaigns. Keep failed logs with separate suffixes.
 if not Path(name+'.ok').exists():
  for i in range(2):
   assert not Path('STOP').exists()
   if Path(name+'.log').exists():
    for f in Path('.').glob(name+'.*'):f.rename(str(f)+'.failed'+str(time.time_ns()))
   p=sp.run([sys.executable,'-B','-u','bench.py',name,str(policy),phase,str(k),str(c)],env=env,pass_fds=(8,))
   if p.returncode==0:break
   if not any(s in Path(name+'.log').read_text().lower() for s in ['out of memory','could not be mapped']):raise RuntimeError(name)
   time.sleep(6)
  assert p.returncode==0
  a=read(name)
  assert len(a)==(8 if phase=='probe' else 3)
  if phase!='probe':
   assert all(u['prompt_hash']==a[0]['prompt_hash'] and u['c']==c and u['k']==k for u in a)
  Path(name+'.ok').write_text(str(policy))
 assert Path(name+'.ok').read_text()==str(policy)
 return read(name)
if sys.argv[1]=='pilot':
 base=run('pstock','stock',4,16,'probe')
 for mode in (1,2):
  tag='p'+str(mode)
  a=run(tag,mode,4,16,'probe')
  trace=re.findall(r'sf32: rows (\d+) slots (\d+) hit (\d+) trim (\d+) cached (\d+)',Path(tag+'.log').read_text())
  assert trace and any(int(x[3]) for x in trace)
  print(mode,check(base,a),'of 58',sum(x['count'] for x in a)/sum(x['sec'] for x in a),len(trace),collections.Counter(x[3] for x in trace))
else:
 mode=int(sys.argv[1])
 for z,k in enumerate([256,128,64,32,16,4,1]):
  for j,c in enumerate([16,8,4,1]):
   rows={}
   for arm in (['stock','adapt'] if (z+j)%2==0 else ['adapt','stock']):
    name=f'{arm}_{k}_{c}'
    rows[arm]=run(name,mode if arm=='adapt' else 'stock',k,c,'matrix')
   matches=check(rows['stock'],rows['adapt'])
   print('PAIR',k,c,matches,'/',3*c,flush=True)
   if matches!=3*c:print('DIFFERENCE',k,c,flush=True)
 print('MATRIX COMPLETE')
