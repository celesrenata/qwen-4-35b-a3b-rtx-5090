import json,re,math
from pathlib import Path
def rows(n):
 a=[json.loads(l) for l in open(n+'.jsonl')]
 assert all(x['count']==sum(map(len,x['ids']))-sum(x['admission_tokens'])==sum(z[2] for z in x['events']) for x in a)
 return a
def signature(a):return [(x['prompt_hash'],x['ids']) for x in a]
def rate(a):return sum(x['count'] for x in a)/sum(x['sec'] for x in a)
def wall(a):return sum(x['wall'] for x in a)
def delta(a,b):return round(100*(b/a-1),3)
for phase in ('cold','matrix'):
 cells={}
 for tag in ['A1','B1','B2','A2']:
  n=phase+tag
  if not Path(n+'.ok').exists():continue
  a=rows(n)
  assert signature(a)==signature(rows(phase+'A1'))
  b=[x for x in a if not x['warm']]
  print(n,sum(x['c'] for x in a),sum(x['count'] for x in b),round(rate(b),2),round(wall(b),3))
  cells[tag]=b
 if len(cells)!=4:continue
 print('K streams A_tps B_tps delta_pct A_wall B_wall delta_pct paired_speed_delta')
 for cell in sorted(set((r['k'],r['c']) for r in b))+[None]:
  d={tag:[x for x in cases if cell==None or (x['k'],x['c'])==cell] for tag,cases in cells.items()}
  a=d['A1']+d['A2'];b=d['B1']+d['B2']
  print(cell,round(rate(a),2),round(rate(b),2),delta(rate(a),rate(b)),round(wall(a),3),round(wall(b),3),delta(wall(a),wall(b)),*[delta(rate(d['A'+i]),rate(d['B'+i])) for i in '12'])
