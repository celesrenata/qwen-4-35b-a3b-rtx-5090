import re,json
from pathlib import Path
from compare import read,ref
for name in ['rollback','flashA','flashB','flashC','spineA','spineB','spine8']:
 data=read(name)
 assert len(data)==(56 if name in ['flashB','spineB','spine8'] else 28)
 assert all(r['ids']==ref[r['j']] and len(r['ids'])==96 for r in data)
 print(name,len(data)*96,'matched')
forced=re.findall(r'rollback expected=(\d+) kept=(\d+) width=(\d+)',Path('rollback.log').read_text())
assert len(forced)==30 and all(int(a)==i%8 and a==b and t=='8' for i,(a,b,t) in enumerate(forced))
assert all(x['ids']==ref[x['j']] for x in map(json.loads,open('rollback.jsonl')))
print('30 forced windows and all continuations matched')
