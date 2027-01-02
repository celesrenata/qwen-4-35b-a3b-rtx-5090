import json,re,csv,statistics as s
from pathlib import Path
from collections import Counter
for label in ('s014','s015c'):
 p=Path(label)/'data'
 if not p.is_dir():continue
 samples=list(csv.reader((p/'telemetry.csv').open(),skipinitialspace=True))
 print(label,len(samples),'samples, thermal slowdown samples',sum('Active' in r[6:8] for r in samples),'peak sampled MiB',max(int(r[-1]) for r in samples))
 times=[]
 for leg in re.findall(r'^captured (\S+)',(p/'stdout').read_text(),re.M):
  prompts=[json.loads(l)['prompt'] for l in (p/(leg+'.jsonl')).read_text().splitlines()]
  pairs=[(int(n),float(t)) for n,t in re.findall(r'done\s+pp=(\d+)/0c\s+.*?tg=256 ([\d.]+)t/s',(p/(leg+'.log')).read_text()) if int(n)>4000]
  assert Counter(n for n,t in pairs)==Counter(prompts),(leg,len(pairs))
  median=s.median(t for n,t in pairs)
  print(leg,round(median,3))
  times.append(median)
 assert len(times)==8
 print('control drift (abs tok/s)',round(abs(times[0]-times[-1]),3),'limit 1.5')

