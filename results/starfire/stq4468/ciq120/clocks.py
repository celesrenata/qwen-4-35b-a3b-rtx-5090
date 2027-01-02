from pathlib import Path
import csv,sys,datetime,statistics,json
from zoneinfo import ZoneInfo
root=Path(sys.argv[1])
samples=[]
for row in csv.reader((root/'clocks.csv').open()):
    stamp=datetime.datetime.strptime(row[0],'%Y/%m/%d %H:%M:%S.%f').replace(tzinfo=ZoneInfo('America/Los_Angeles')).timestamp()
    samples.append((stamp,*map(float,row[1:])))
print('run,elapsed_s,clock_samples,mean_sm_mhz,min_sm_mhz,mean_power_w,max_gpu_c,mean_busy_pct,max_used_mib')
for f in sorted(root.glob('[0-7]-*/results.jsonl')):
    j=json.loads(f.read_text())
    end=f.stat().st_mtime
    group=[x for x in samples if end-j['elapsed']<=x[0]<=end]
    _,sm,mem,power,temp,busy,used=zip(*group)
    print(f.parent.name,round(j['elapsed'],4),len(group),round(statistics.mean(sm),2),min(sm),round(statistics.mean(power),2),max(temp),round(statistics.mean(busy),2),max(used),sep=',')
