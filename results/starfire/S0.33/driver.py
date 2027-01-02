import sys,os,time,json,subprocess as sp,hashlib
from pathlib import Path
def rows(name):
 return list(map(json.loads,open(name+'.jsonl')))
def speed(a):
 return sum(x['count'] for x in a)/sum(x['sec'] for x in a)
def compare(a,b):
 assert len(a)==len(b)
 assert all(x['prompt_hash']==y['prompt_hash'] for x,y in zip(a,b))
 return sum(i!=j for x,y in zip(a,b) for i,j in zip(x['ids'],y['ids']))
def run(name,mode,phase='screen',k=1,c=16):
 if Path(name+'.ok').exists():
  assert Path(name+'.ok').read_text()==mode
  return rows(name)
 env=os.environ.copy()
 if mode in ('gbase','chain','norm','both'):env['ALT']='/tmp/sf33-celes/gdn34/bin/basalt'
 if mode!='stock':
  env.update(SF31_WARM=Path('heat4.txt').read_text().strip(),SF31_RANK='1',SF31_RECLAIM='1',SF32_ADAPT='1')
 if mode in ('direct','group','group48','slim','combo','wide','s34','s35'):
  env.update(SF33_DIRECT='1')
 if mode in ('group','group48','combo','wide'):env['SF33_GROUP']='48' if mode=='group48' else '32'
 if mode in ('slim','combo'):env['SF33_SLIM']='1'
 if mode=='pf':env['TUNE']='hc_pf_next=1,head_pf=4'
 if mode.startswith('cut'):
  env['TUNE']='cum_scale='+str(int(mode[3:])/100)
 if mode in ('cost','guard','hybrid'):env['BASALT_EXP_DRAFT_COST']='1'
 if mode in ('guard','hybrid'):env['SF35_FEASIBLE']='1'
 if mode in ('chain','both','hybrid'):env['SF34_CHAIN']='1'
 if mode in ('norm','both','hybrid'):env['SF34_NORM']='128'
 if phase=='probe':env.update(SF33_TRACE='1')
 for attempt in range(2):
  assert not Path('STOP').exists()
  if Path(name+'.log').exists():
   dest=Path('failed')/f'{name}_{time.time_ns()}'
   dest.mkdir(parents=True)
   for f in Path('.').glob(name+'.*'):f.rename(dest/f.name)
  ret=sp.run([sys.executable,'-B','-u','bench.py',name,mode,phase,str(k),str(c)],env=env,pass_fds=(8,))
  if ret.returncode==0:break
  if 'out of memory' not in Path(name+'.log').read_text().lower():raise RuntimeError(name)
  time.sleep(4)
 assert ret.returncode==0
 a=rows(name)
 assert a and all(x['count']>0 for x in a)
 Path(name+'.ok').write_text(mode)
 print('FINISHED',name,round(speed([x for x in a if not x['warm']]),2))
 return a
def main():
 job,*args=sys.argv[1:]
 if job=='pilot':
  run('trace','group','probe')
  run('profile','base','profile')
  run('timing','base','timing')
 elif job=='screen':
  ref=None
  for mode in args:
   x=run('screen_'+mode,mode)
   if ref is None:ref=x
   print('SCREEN',mode,compare(ref,x),'different')
 elif job=='matrix':
  chosen=args[0]
  for c,order in [(16,[0,1,2]),(8,[1,2,0]),(4,[2,0,1]),(1,[0,2,1])]:
   table={}
   for i in order:
    tag=['stock','s32','s33'][i]
    mode=['stock','s32',chosen][i]
    a=run(f'{tag}_{c}',mode,'full',1,c)
    assert len(a)==17
    table[tag]=a
   print('PARITY',c,compare(table['stock'],table['s32']),compare(table['stock'],table['s33']))
  print('MATRIX COMPLETE')
 elif job=='batch':
  for arg in args:run(*arg.split(':'))
 else:run(job,*args)
if __name__=='__main__':main()

