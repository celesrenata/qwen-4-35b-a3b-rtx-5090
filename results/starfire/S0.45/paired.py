from pathlib import Path
import csv,json,statistics
labels=['A1','B1','B2','A2']
runs=[]
for name in labels:
 rows=list(map(json.loads,open(name+'.jsonl')))
 assert len(rows)==20 and sum(r['c'] for r in rows)==44
 assert name+' validated 44' in Path('campaign.log').read_text()
 runs.append([r for r in rows if not r['warm']])
assert all(json.load(open(n+'.args'))[1:]==json.load(open('A1.args'))[1:] for n in labels)
for group in zip(*runs):
 for f in ['prompt_hash','c','k','ids','count','admission_tokens','limit','r']:
  assert all(r[f]==group[0][f] for r in group),f
def t(rows):return sum(r['count'] for r in rows)/sum(r['sec'] for r in rows)
def wall(rows):return sum(r['wall'] for r in rows)
def d(a,b):return 100*(b/a-1)
with open('paired.csv','w') as out:
 w=csv.writer(out)
 w.writerow(['prompt_K','streams','CLOCK_tps','gate45_tps','delta_pct','pair1_pct','pair2_pct','CLOCK_wall_s','gate45_wall_s','wall_delta_pct','tokens_per_arm'])
 for key in sorted(set((r['k'],r['c']) for r in runs[0]))+[('all','all')]:
  a,b,c,e=[[r for r in run if (r['k'],r['c'])==key or key[0]=='all'] for run in runs]
  x=a+e;y=b+c
  vals=[t(x),t(y),d(t(x),t(y)),d(t(a),t(b)),d(t(e),t(c)),wall(x),wall(y),d(wall(x),wall(y))]
  row=[*key,*[round(q,3) for q in vals],sum(r['count'] for r in x)]
  w.writerow(row);print(*row)
print('measured sequences',sum(r['c'] for run in runs for r in run))
