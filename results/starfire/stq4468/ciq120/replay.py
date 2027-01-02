from pathlib import Path
from statistics import median,mean
import sys
root=Path(sys.argv[1])
hashes=(root/'output.sha256').read_text().splitlines()
assert len(hashes)==4 and len(set(hashes))==1
files=sorted(root.glob('*.replay'))
assert [p.stem.split('-')[1] for p in files]==['base','wide','wide','base']
plans=None
for idx in range(2):
    for mode in (0,1):
        med=[]
        for path in files:
            lines=path.read_text().splitlines()
            assert lines[-1]=='exact'
            current=[s for s in lines if s.startswith('plan ')]
            if plans is None:plans=current
            assert current==plans and len(plans)==2
            times=[float(s.split()[3]) for s in lines if s.startswith(f'time {idx} {mode} ')]
            assert len(times)==8 and min(times)>0
            med.append(median(times))
        base=mean([med[0],med[3]])
        sample=mean(med[1:3])
        print(plans[idx].split()[2],mode,base,sample,100*(sample/base-1))
