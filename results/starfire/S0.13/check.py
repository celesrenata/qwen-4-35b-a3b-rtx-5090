from plan_gate import gate
from pathlib import Path
import json,math
log=Path('thresholds.txt').read_text()
for path in ['../S0.12/data/stdout','data/stdout']:
    out=Path(path).read_text()
    rows,ok=gate(out,log)
    assert len(rows)==6 and not ok
    assert all(math.ceil(100/b)*1024==n for _,n,b in rows)
    assert gate(out,log.replace('5120 tokens','4096 tokens'))[1]
    for bad in ['',log+log]:
        try:gate(out,bad)
        except ValueError:continue
        raise AssertionError
    print(path,rows)
def read(k):return list(map(json.loads,Path('data/c4_spec_'+k+'.jsonl').read_text().splitlines()))
for a,b in zip(read('fwd'),read('again')):
    changed=sum(x!=y for x,y in zip(a['tokens'],b['tokens']))
    assert changed==(256 if 4096<=a['prompt']<5120 else 0)
    print(a['i'],a['prompt'],changed,a['sha']==b['sha'])
assert json.loads(Path('data/restoration.jsonl').read_text().splitlines()[-1])['verdict']=='RESTORED'
