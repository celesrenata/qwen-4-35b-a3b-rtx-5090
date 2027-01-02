"""Choose graph shapes at launch from recent completed workload and VRAM."""
from pathlib import Path
import json,re,collections,subprocess
def learn(folder):
 d=Path(folder)
 runs=[json.loads(x) for x in (d/'A1.jsonl').read_text().splitlines()]
 peak=max(r['c'] for r in runs)
 counts=collections.Counter()
 for tag in ['A1','B1','B2','A2']:
  s=(d/(tag+'.log')).read_text()
  seen={int(x) for x in re.findall(r'sf46: rows=(\d+) slots=\d+',s)}
  missed={int(x) for x in re.findall(r'sf46: capture rows=(\d+) batch=1',s.split('sf31: warm')[-1])}
  counts.update(seen)
  counts.update(missed)
 return peak,dict(counts)
def choose(peak,counts,free,total,default):
 # Conservative ready estimate from previous control. Charge external use twice
 # if it was also present in the reference. Allow 6 MiB per graph.
 reserve=total-2692-152+1536
 budget=min(180,max(0,free-reserve))
 if budget<24:raise ValueError('insufficient headroom')
 order={int(z):i for i,z in enumerate(default)}
 eligible={int(x) for x in counts if 1<=int(x)<=min(96,8*peak)}
 ranked=sorted(eligible,key=lambda x:(-counts[x],order.get(x,100),x))
 ranked.extend(int(x) for x in default if int(x) not in eligible and int(x)<=8*peak)
 limit=min(budget//6, max(4,len(eligible)+2))
 return list(map(str,ranked[:limit]))
def select(default):
 p=json.load(open('prior.json'))
 total,free=map(int,subprocess.check_output(['nvidia-smi','--query-gpu=memory.total,memory.free','--format=csv,noheader,nounits'],text=True).split(','))
 selected=choose(p['peak'],{int(k):v for k,v in p['counts'].items()},free,total,default)
 print('prior peak',p['peak'],'free',free,'shapes',selected,flush=True)
 return selected
if __name__=='__main__':
 default=json.load(open('guard35.env'))['SF31_WARM'].split()
 for folder in ('../FOXFIRE-50','../FOXFIRE-51'):
  peak,counts=learn(folder)
  hi=choose(peak,counts,32607,32607,default)
  lo=choose(peak,counts,31400,32607,default)
  assert 4<=len(lo)<len(hi)<=30 and len(set(hi))==len(hi)
  assert max(map(int,hi))<=8*peak
  print(peak,len(hi),len(lo),hi)
 Path('prior.json').write_text(json.dumps(dict(peak=peak,counts=counts)))
