"""Offline only. Run in results/starfire/S0.19 with the recovered score.py."""
from math import comb
import gzip,json
from router import suspicious

def compare(records):
    wins=losses=correct=selected=completion=prompt=0
    for baseline,alternative,use,retry in records:
        out=alternative if use else baseline
        selected+=use
        correct+=out[0]
        wins+=out[0] and not baseline[0]
        losses+=baseline[0] and not out[0]
        for _,usage in ([baseline,out] if use and retry else [out]):
            completion+=usage['completion_tokens']
            prompt+=usage['prompt_tokens']
    n=wins+losses
    p=min(1,2*sum(comb(n,i) for i in range(min(wins,losses)+1))/2**n)
    return dict(tasks=len(records),correct=correct,high=selected,wins=wins,losses=losses,
                paired_p=p,completion=completion,prompt=prompt)

def main():
    import score
    low,high=score.arms['blow'],score.arms['bhigh']
    with gzip.open('inputs.gz') as f:
        cases=[(i,b) for seed,i,b in map(json.loads,f) if seed=='b']
    if len(cases)!=145 or len(set(i for i,_ in cases))!=145 or set(low)!=set(high) or set(low)!={i for i,_ in cases}:
        raise ValueError('Incomplete or unpaired archive')
    for i,_ in cases:
        if low[i]['usage']['prompt_tokens']!=high[i]['usage']['prompt_tokens']:
            raise ValueError('Prompt length differs '+i)
    for mode in ('low','high','long_first','unsupported_retry'):
        rows=[]
        for i,b in cases:
            a,h=low[i],high[i]
            retry=mode=='unsupported_retry'
            use=suspicious(b,a) if retry else (mode=='high' or (mode=='long_first' and a['usage']['prompt_tokens']>=65536))
            rows.append(((bool(score.good(a)),a['usage']),(bool(score.good(h)),h['usage']),use,retry))
        print(mode,json.dumps(compare(rows),sort_keys=True))
if __name__=='__main__':main()
