from pathlib import Path
import sys,json
root=Path(sys.argv[1])
# Decide from prior windows only. No timing or unobserved continuation inference.
for minimum in (2,4,6,7):
    tally={k:[0,0,0,0] for k in ('repeat','code')}
    for d in root.glob('*-1-14'):
        log=(d/'draft.log').read_text().splitlines()
        idx=[i for i,l in enumerate(log) if l.startswith('R ')]+[len(log)]
        for i,r in enumerate(map(json.loads,(d/'results.jsonl').read_text().splitlines())):
            if r['trial']<0:continue
            z=tally[r['keys'][0].rstrip('0123456789')]
            wide=False
            for l in log[idx[i]:idx[i+1]]:
                if not l.startswith('W '):continue
                _,t,a,sfx,*_=l.split(); t,a,sfx=map(int,(t,a,sfx))
                if t>8:
                    z[0]+=1;z[1]+=int(wide)
                    z[2]+=max(0,a-7);z[3]+=max(0,a-7)*wide
                observed=min(t,16 if wide else 8)-1
                wide=bool(sfx and observed>=minimum and min(a,observed)*100>=85*observed)
    print(minimum,tally)
