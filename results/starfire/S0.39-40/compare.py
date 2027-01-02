from pathlib import Path
import json,re,collections
from statistics import mean
def read(n):
 a=[json.loads(l) for l in open(n+'.jsonl')]
 assert len(a)>0 and sum(t['c'] for t in a)==int(Path(n+'.ok').read_text())
 for r in a:
  assert len(r['ids'])==r['c'] and r['count']==sum(map(len,r['ids']))-sum(r['admission_tokens'])==sum(z[2] for z in r['events'])
  assert gold.setdefault(r['prompt_hash'],r['ids'])==r['ids']
 return [t for t in a if not t['warm']]
def delta(a,b):return round((b/a-1)*100,3)
def t(a):return sum(t['count'] for t in a)/sum(t['sec'] for t in a)
def wall(a):return sum(t['wall'] for t in a)
gold={}
runs={p.stem:read(p.stem) for p in sorted(Path('.').glob('*.ok'))}
print(len(runs),'runs',sum(int(Path(n+'.ok').read_text()) for n in runs),'sequences',len(gold),'prompts')
for k in (64,128,256):
 for mode in ('clock','recent','freq'):
  n=mode+str(k)
  if n not in runs:continue
  vals=[list(map(int,row)) for row in re.findall('sf37trim: calls=(\\d+) misses=(\\d+) lookups=(\\d+) bytes=(\\d+) overflow=(\\d+)',Path(n+'.log').read_text())]
  assert len(vals)==(10 if k==256 else 40),(n,len(vals))
  calls,miss,look,size,over=map(sum,zip(*vals))
  if mode=='clock':base=miss
  assert size==2304*miss and not over
  print(n,look,miss,round(size/2**20,2),delta(base,miss))
for start,mode in [(0,'recent'),(4,'freq')]:
 labels=[__import__('sys').argv[1]+str(start+i)+m for i,m in enumerate(['clock',mode,mode,'clock'])]
 for n in labels:
  if n in runs:print(n,round(t(runs[n]),3),round(wall(runs[n]),3))
 if not all(n in runs for n in labels):continue
 for key in sorted(set((r['k'],r['c']) for r in runs[labels[0]]))+[None]:
  a,b,c,d=[[r for r in runs[n] if key is None or (r['k'],r['c'])==key] for n in labels]
  assert all([r['prompt_hash'] for r in s]==[r['prompt_hash'] for r in a] for s in (b,c,d))
  print(mode,key,round(t(a+d),2),round(t(b+c),2),delta(t(a+d),t(b+c)),delta(t(a),t(b)),delta(t(d),t(c)),delta(wall(a+d),wall(b+c)))
