import json,os,subprocess as sp,sys
from pathlib import Path
base=json.load(open("guard35.env"))
for key in ['SF35_FEASIBLE','BASALT_EXP_DRAFT_COST']:base.pop(key)
def run(name,mode,phase="screen",resident=35260):
 env=dict(os.environ,**{k:v for k,v in base.items() if k not in os.environ})
 env.update(PF='4096',RESIDENT=str(resident),MIN_FREE="1150",LEVELS="16,64",REPS="2")
 if mode in ('cost','guard'):env['BASALT_EXP_DRAFT_COST']='1'
 if mode=='guard':env['SF35_FEASIBLE']='1'
 if phase=='full':env.update(SF33_SLIM='1',SF33_DIRECT='1')
 sp.run([sys.executable,'-u','bench.py',name,mode,phase,'1','4'],env=env,pass_fds=(8,),check=True)
 rows=[json.loads(l) for l in open(name+'.jsonl')]
 ref='base0' if phase=='screen' else 'hot0'
 gold=[json.loads(l) for l in open(ref+'.jsonl')]
 assert [(r['prompt_hash'],r['ids']) for r in rows]==[(r['prompt_hash'],r['ids']) for r in gold]
 Path(name+'.ok').write_text(str(sum(len(r['ids']) for r in rows)))
for i in range(3):
 modes=['base','cost','guard']
 for m in modes[i:]+modes[:i]:run(m+str(i),m)
for i,r in enumerate([35260,49152,49152,35260]):run('hot'+str(i),'slim','full',r)
