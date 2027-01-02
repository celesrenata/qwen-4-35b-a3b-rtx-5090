import json
def traces(p):return [json.loads(x) for x in open(p+'trace.jsonl')]
old={(t['mode'].split('-')[1],t['ledger']):t for t in traces('../FOXFIRE-58/')}
for t in traces('attempt1/'):
 a,e,k,w,g,i=t['mode'].split('-')
 if a!='C' or e!='low' or k!='256' or w!='16' or i not in ('2','3'):continue
 r=old[g,t['ledger']]
 if r['key']!=t['key'] or r['ids']!=t['ids']:
  print(g,i,t['ledger'],r['key']==t['key'],len(r['ids']),len(t['ids']),next((j for j,(x,y) in enumerate(zip(r['ids'],t['ids'])) if x!=y),None))
