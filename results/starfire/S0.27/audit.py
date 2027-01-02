import json,re
from pathlib import Path
from compare import ref,read as short
from summary import audit
from longreport import read,stats
hits=re.findall(r'rollback expected=(\d+) kept=(\d+)',Path('rollback.log').read_text())
assert len(hits)==30 and all(a==b for a,b in hits) and len(set(hits))==8
assert all(x["ids"]==ref[x["j"]] for x in map(json.loads,open("rollback.jsonl")))
print("Forced windows",len(hits),"matched, widths",sorted(set(a for a,b in hits)))
for name in 'direct v128 v256 v512 v1024 adapt tile smart flash repeat rollback'.split():
 rows=short(name)
 assert len(rows)==(56 if name=='repeat' else 28)
 assert all(x['ids']==ref[x['j']] for x in rows)
 print(name,len(rows),'short sequences matched')
for name in ['direct','adapt']:
 events=re.findall(r'SF27 timing ([\d.]+) ([\d.]+)',Path(name+'.log').read_text())
 print(name,len(events),'events, avg prep/graph us incl warmup',*[round(sum(map(float,col))*1000/len(col),2) for col in zip(*events)])
for name in 'target df tuned original conf'.split():
 rows=audit(name)
 assert len(rows)==(42 if name in ('df','tuned') else 21)
 print(name,'decode, request, acceptance, prefill, tokens',stats(rows))
 print('256K by task',[stats([x for x in rows if x['j']==j])[0] for j in range(18,21)])
 print('per pass',[stats([x for x in rows if x['r']==r])[0] for r in sorted(set(x['r'] for x in rows))])
 print('prefill cache loans incl warmups',Path(name+'.log').read_text().count('a read lends'))

