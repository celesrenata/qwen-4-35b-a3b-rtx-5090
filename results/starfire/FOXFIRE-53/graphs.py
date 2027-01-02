import json,re
from pathlib import Path
for label in ['A1','B1','B2','A2','B3','A3','A4','B4']:
 f=Path(label+'.log')
 if not f.exists():continue
 s=f.read_text()
 warm=re.search(r'sf31: warm (\d+) shapes ([\d.]+) MiB ([\d.]+) ms',s)
 if not warm:continue
 shape=lambda t:list(map(int,re.findall(r'sf46: capture rows=(\d+) batch=1',t)))
 early=shape(s[:warm.start()])
 late=shape(s[warm.end():])
 assert early==list(map(int,json.load(open(label+'.env'))['SF31_WARM'].split()))
 print(label,warm.groups(),'late',late,'load',Path(label+'.load').read_text().strip(),'first',json.loads(open(label+'.jsonl').readline())['wall'])
