import csv,re,json
from pathlib import Path
keys=['gate_up','VRAM hits','hc-read1+router','shared+quant','copy+combine','kv-resolve','attention','scores+topk','out-proj','head']
def write(file,header,rows):
 with open(file,'w') as f:
  w=csv.writer(f);w.writerow(header)
  for r in rows:w.writerow([round(v,4) if type(v)==float else v for v in r])
def avg(rows):
 n=sum(r[0] for r in rows)
 return [n]+[sum(r[0]*r[i] for r in rows)/n for i in range(1,len(rows[0]))]
allrows=[];batch=[];solo=[];rates=[];intervals=[]
for p in sorted(Path('.').glob('*x*.jsonl')):
 tag=p.stem
 if tag+' validated' not in Path('campaign.log').read_text(): continue
 waves=list(map(json.loads,p.read_text().splitlines()))[1:]
 assert len(waves)==4
 n=sum(r['count'] for r in waves)
 rates.append([tag,n,n/sum(r['sec'] for r in waves),sum(r['wall'] for r in waves)])
 if tag.endswith('t'):continue
 s=p.with_suffix('.log').read_text()
 if tag.startswith('1x'):
  rows=re.findall(r'decode timing: (\d+) windows, slot 0, avg T ([\d.]+), ([\d.]+) tokens/window, ([\d.]+) ms/window: shared verify ([\d.]+)',s)
  assert len(rows)==5,(tag,len(rows))
  solo.append([tag]+avg([list(map(float,r)) for r in rows[1:]]))
  continue
 rows=[];allwave=[]
 for wave,part in enumerate(s.split('slot 0 takes ')[2:],1):
  for i,m in enumerate(re.finditer(r'(\d+) windows, ([\d.]+) rows each: window ([\d.]+) ms \(commit ([\d.]+), draft ([\d.]+)\).*?GPU stages \(ms/window\):(.*?) \| total ([\d.]+) ms/window over (\d+) windows.*?per window: ([\d.]+) slots, ([\d.]+) tokens kept, ([\d.]+) drafts offered, ([\d.]+) accepted',part,re.S)):
   a=m.groups()
   if i==0 or a[0]!=a[7]:continue
   v=list(map(float,a[:5]+a[6:7]+a[8:]))+[sum(map(float,re.findall(' '+re.escape(k)+r' ([\d.]+)',a[5]))) for k in keys]
   allwave.append(v)
   if v[6]!=4:continue
   rows.append(v);intervals.append([tag,wave,i]+v)
 if allwave:allrows.append([tag]+avg(allwave))
 if rows:batch.append([tag]+avg(rows))
h=['cell','windows','rows','window_ms','commit','draft','gpu_ms','slots','kept','offered','accepted']+keys
write('intervals.csv',h[:1]+['wave','interval']+h[1:],intervals)
write('batch.csv',h,batch)
write('tails.csv',h,allrows)
write('solo.csv',['cell','windows','T','kept','window_ms','verify_ms'],solo)
write('rates.csv',['cell','tokens','decode_tps','wall_s'],rates)
