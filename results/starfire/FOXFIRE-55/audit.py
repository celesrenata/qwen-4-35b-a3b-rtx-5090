import json,re,statistics,sys,collections
from pathlib import Path
cases=json.load(open('manifest.json'))
allrows={}
final='--final' in sys.argv
total=0
for arm in ['stock','wide','half']:
 if not Path(arm+'.info').exists():
  assert not final
  continue
 info=Path(arm+'.info').read_text()
 assert all(x in info for x in ['batch_slots=16','kv_resident=40960','context=262144','spill_experts=0','expert_slots=10240','spec=8'])
 log=Path(arm+'.log').read_text()
 assert re.findall(r'decode/verify selection budget (\d+) cells \(pack 2048\), prompt (\d+)',log)==[('2048' if arm=='half' else '4096','2048')]
 records=re.findall(r'prompt (\d+) tokens = (\d+) reused \+ (\d+) read in (\d+) ms',log)
 expected=cases if arm!='stock' else [r for r in cases if r['seed']==55193 and r['k'] in (4,256) and r['effort']=='off']
 out=list(map(json.loads,open(arm+'.jsonl')))
 if final:assert len(out)==len(expected)==len(records)
 data={}
 for i,row in enumerate(out):
  c=expected[i];n=c['n']
  assert c['name']==row['name']
  f=row['done'].split()
  assert int(f[1])==len(row['ids']) and int(f[2])==int(f[14])==n and int(f[8])==0
  if i<len(records):assert list(map(int,records[i][:3]))==[n,0,n]
  total+=n
  data[row['name']]=row['ids']
 allrows[arm]=data
 print(arm,len(out),'requests',collections.Counter(r['done'].split()[5] for r in out))
 for k in [4,64,128,256]:
  rs=[r for r in out if r['name'].startswith(str(k)+'-')]
  if rs:print(k,len(rs),'median prefill',round(statistics.median(1000*(1024*k-512)/float(r['done'].split()[3]) for r in rs)))
print('inputs',total)
for a,b in [('stock','wide'),('wide','half')]:
 if b in allrows:
  keys=allrows[a].keys() & allrows[b].keys()
  diffs=sorted(k for k in keys if allrows[a][k]!=allrows[b][k])
  print(a,b,'identical',len(keys)-len(diffs),'of',len(keys),'differences',diffs[:10])
if final:
 assert 'PASS campaign' in Path('campaign.log').read_text()
 assert json.load(open('wide.args'))==json.load(open('half.args'))
 assert json.load(open('wide.args'))[1:]==json.load(open('stock.args'))[1:]
