from statistics import mean,median
from math import exp
from pathlib import Path
import json
for mode in ['x1','x2','watch-x1','watch-x2']:
    r=json.loads(Path(mode+'.json').read_text())
    assert len(r) in (256,320)
    print(mode, 'rows',len(r), 'top-1 matches',sum(x[2]==x[3] for x in r),
          'FP32 target hits',sum(x[1]==x[2] for x in r),'candidate target hits',sum(x[1]==x[3] for x in r),
          'mean KL',mean(x[4] for x in r),'median KL',median(x[4] for x in r),
          'max KL',max(x[4] for x in r),'PPL ratio',exp(mean(x[5] for x in r)))
