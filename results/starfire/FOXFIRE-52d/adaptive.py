"""Choose graph shapes at launch from recent completed workload and VRAM."""
from pathlib import Path
import time,json,re,collections,subprocess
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
def choose(peak,counts,free,total,default,footprint=None):
 # Use the reference launch footprint and retain the 1536 MiB ready guard.
 # Charge 6 MiB per graph. The 28268 MiB sample floor allows 512 MiB
 # below the observed idle 28780 MiB before any candidate load.
 reserve=(total-2692-152 if footprint is None else footprint)+1536
 budget=min(180,max(0,free-reserve))
 if budget<24:raise ValueError('insufficient headroom')
 order={int(z):i for i,z in enumerate(default)}
 eligible={int(x) for x in counts if 1<=int(x)<=min(96,8*peak)}
 ranked=sorted(eligible,key=lambda x:(-counts[x],order.get(x,100),x))
 ranked.extend(int(x) for x in default if int(x) not in eligible and int(x)<=8*peak)
 limit=min(budget//6, max(4,len(eligible)+2))
 return list(map(str,ranked[:limit]))
def sample(label):
 vals=[]
 for i in range(180):
  total,free=map(int,subprocess.check_output(['nvidia-smi','--query-gpu=memory.total,memory.free','--format=csv,noheader,nounits'],text=True).split(','))
  vals.append(free)
  if len(vals)>=4 and min(vals[-4:])>=28268 and max(vals[-4:])-min(vals[-4:])<96:break
  time.sleep(.5)
 else:raise RuntimeError(('unsettled device',vals))
 Path(label+'.free').write_text(json.dumps(vals))
 return total,min(vals[-4:])
def select(default,total,free):
 p=json.load(open('prior.json'))
 ref=min(json.loads(Path('A1.free').read_text())[-4:])
 ready=int(re.search(r'vram_free_mib=(\d+)',Path('A1.info').read_text())[1])
 graph=float(re.search('sf31: warm [0-9]+ shapes ([0-9.]+)',Path('A1.log').read_text())[1])
 footprint=ref-ready-int(graph)
 selected=choose(p['peak'],{int(k):v for k,v in p['counts'].items()},free,total,default,footprint)
 print('prior peak',p['peak'],'free',free,'control footprint',footprint,'shapes',selected,flush=True)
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
