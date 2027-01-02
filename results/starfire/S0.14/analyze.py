import json,re,sys,hashlib
from pathlib import Path
from collections import Counter
p=Path(sys.argv[1])
def read(f):return [json.loads(l) for l in f.read_text().splitlines()]
refs={k:read(Path('../S0.13/data/c4_spec_'+v+'.jsonl')) for k,v in [(4096,'fwd'),(5120,'again')]}
maps=set()
for f in sorted(p.glob('c4_*.jsonl')):
 rows=read(f)
 threshold=int(f.stem.split('_')[-1])
 plan=f.with_suffix('.plan').read_text()
 assert f'threshold={threshold} fraction=0.5500 swaps=55' in plan
 chunks=re.findall(r'T=(\d+) start=0 ring=33 src=1 all=(\d) map=(\w+) missing=0',plan)
 assert len(rows)==12 and len(chunks)==12,(f,len(rows),len(chunks))
 assert Counter(int(t) for t,_,_ in chunks)==Counter(r['prompt']-5 for r in rows)
 for t,a,m in chunks:
  assert int(a)==(int(t)>=threshold)
  maps.add(m)
 for i,r in enumerate(rows):
  assert r['i']==i and r['n']==256 and r['finish']=='length'
  assert len(r['tokens'])==256 and hashlib.sha256(b''.join(bytes.fromhex(t[0]) for t in r['tokens'])).hexdigest()==r['sha']
  assert r['tokens']==refs[threshold][i]['tokens'],(f,i)
 print(f.stem,'matched all 3072 token records','streamed',sum(int(a) for _,a,_ in chunks))
assert len(maps)==1 and len(list(p.glob('c4_*.jsonl')))==8
print('one map',maps)
print('S0.13 reference differences across thresholds, answers',[i for i in range(12) if refs[4096][i]['sha']!=refs[5120][i]['sha']])
print('S0.13 reference differences across thresholds, first records',[i for i in range(12) if refs[4096][i]['tokens'][0]!=refs[5120][i]['tokens'][0]])
assert json.loads((p/'restoration.jsonl').read_text().splitlines()[-1])['verdict']=='RESTORED'
