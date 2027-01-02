"""Whole-device samples between engine launches. Process samples are in the request logs."""
from datetime import datetime,timedelta
import json,sys,csv
from pathlib import Path
from statistics import median
def time(s):return datetime.strptime(s,'%Y/%m/%d %H:%M:%S.%f')
samples=list(csv.reader(open(sys.argv[1])))
date=samples[0][0].split(' ')[0]
boundaries=[]
for s in Path(sys.argv[2]).read_text().splitlines():
    v=s.split()
    if len(v)==3 and v[1] in ('20480','262144'):
        boundaries.append((v[0],time(date+' '+v[2]+'.0')))
    if s.startswith('shared-fp32 20'):
        boundaries.append(('end',datetime.fromisoformat(v[1]).replace(tzinfo=None)))
        break
assert len(boundaries)==13
out={}
for (label,start),(_,end) in zip(boundaries,boundaries[1:]):
    series=[r for r in samples if start<=time(r[0])<end]
    busy=[r for r in series if int(r[5])>=90]
    out[label]=dict(board_peak_mib=max(int(r[6]) for r in series),peak_c=max(float(r[4]) for r in series),
        busy_samples=len(busy),busy_median_sm_mhz=median(int(r[1]) for r in busy),busy_median_w=median(float(r[3]) for r in busy))
print(json.dumps(out,indent=2))
