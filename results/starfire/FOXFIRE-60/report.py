import csv,statistics as st,json,collections
def records(f):return list(csv.DictReader(open(f+'.csv')))
changes=records('changes');rows=records('requests');waves=records('waves')
print('## Median latency by request type\n')
print('All values are client seconds to stream completion. Each cell compares the FOXFIRE 58 reference B to the adaptive F candidate. Stream counts are simultaneous client launches. Single streams use separate JSON and tool calls. The other rows use half of each.\n')
print('| Effort | Window | Clients | JSON B → F | Tool B → F | F peak output overlap |')
print('|---|---:|---:|---:|---:|---:|')
for effort in ['off','low','high','xhigh']:
 for k in ['4','64','256']:
  for w in ['1','4','8','16']:
   v={r['kind']:r for r in changes if (r['effort'],r['k'],r['w'])==(effort,k,w) and r['group']!='tools'}
   def cell(key):return f"{float(v[key]['B']):.3f} → {float(v[key]['F']):.3f}"
   peak=sorted(set(int(x['peak']) for x in waves if x['mode'].startswith(f'F-{effort}-{k}-{w}-') and '-tools-' not in x['mode']))
   print('|',effort,'|',k+'K','|',w,'|',cell('json'),'|',cell('tool'),'|','–'.join(str(i) for i in sorted(set([min(peak),max(peak)]))),'|')
print('\n## How scheduling changed the 16-client workload at 256K\n')
print('The static reference uses native opening alone for off and the fixed FOXFIRE 59 scheduler for the three thinking modes. Tool-only rows compare against B.\n')
print('| Effort | Group | Type | B p50 | Static p50 | F p50 | F p95 | F correct | F reuse |')
print('|---|---|---|---:|---:|---:|---:|---:|---:|')
for r in changes:
 if r['w']!='16' or r['k']!='256':continue
 p=r['C'] or r['D']
 u=[x for x in rows if x['arm']=='F' and all(x[a]==r[a] for a in ['effort','w','k','group','kind'])]
 print('|',r['effort'],'|',r['group'],'|',r['kind'],'|',r['B'],'|',p or '—','|',r['F'],'|',r['p95'],'|',str(sum(int(x['correct']) for x in u))+'/'+r['n'],'|',r['reuse']+'%','|')
print('\n## Matched cost and correctness\n')
for a in 'BF':
 v=[r for r in rows if r['arm']==a]
 print(f"- {a} produced {sum(int(x['output']) for x in v):,} completion tokens across {len(v)} requests. Exact answers were {sum(int(x['correct']) for x in v)}/{len(v)}.")
print()
print('The applied workload cap was 704 completion tokens except for the eight added tool-only cases, which used 384. These are structured-output fixture measurements and do not establish performance on unrestricted reasoning.')
