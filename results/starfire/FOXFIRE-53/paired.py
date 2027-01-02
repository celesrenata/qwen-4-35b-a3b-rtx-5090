from pathlib import Path
import json,re,statistics as s
def run(tag):
 xs=[r for r in map(json.loads,open(tag+'.jsonl')) if not r['warm']]
 assert len(xs)==12
 log=Path(tag+'.log').read_text()
 warm=re.search(r'sf31: warm (\d+) shapes ([\d.]+) MiB ([\d.]+) ms',log)
 late=re.findall(r'sf46: capture rows=(\d+) batch=1',log[warm.end():])
 load=float(Path(tag+'.load').read_text())
 rate=sum(r['count'] for r in xs)/sum(r['sec'] for r in xs)
 wall=sum(r['wall'] for r in xs)
 print(tag,round(load,3),warm.groups(),late,round(rate,3),round(wall,3))
 return [rate,wall,load,len(late)]
pairs=[]
for i in '1234':
 if not all(t+i+' validated 84' in Path('campaign.log').read_text() for t in 'AB'):continue
 a,b=[run(t+i) for t in 'AB']
 pairs.append([100*(y/x-1) for x,y in zip(a,b)])
print('paired changes decode,wall,load,late',[[round(x,2) for x in row] for row in pairs])
print('medians',[round(s.median(col),3) for col in zip(*pairs)])
