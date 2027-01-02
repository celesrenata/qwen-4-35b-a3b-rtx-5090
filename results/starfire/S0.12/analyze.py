import json,pathlib,sys,statistics as st,random
rng=random.Random(902817)
def read(c,arm):
    p=pathlib.Path(f'c{c}_{arm}.jsonl')
    if not p.exists():return []
    return [json.loads(l) for l in p.read_text().splitlines()]
def pct(xs,f):
    s=sorted(xs);return s[round(f*(len(s)-1))]
def estimate(x,c):
    groups=[x[i:i+c] for i in range(0,len(x),c)]
    vals=[st.median(sum(rng.choices(groups,k=len(groups)),[])) for _ in range(10000)]
    return [round(z,3) for z in [st.median(x),pct(vals,.025),pct(vals,.975)]]
def compare(c,arm):
    a,b,d,e=[read(c,x) for x in ['incumbent_a',arm+'_a',arm+'_b','incumbent_b']]
    if any(len(z)!=24 for z in (a,b,d,e)):return None
    for r in zip(a,b,d,e):
        assert all(len({t[k] for t in r})==1 for k in ['i','sha','count','finish','prompt','length'])
    def aggregate(z):
        return sum(x['count'] for x in z)/(max(x['end'] for x in z)-min(x['start'] for x in z))
    summary=[]
    for i in (0,12):
        A,B,D,E=[z[i:i+12] for z in (a,b,d,e)]
        gains=[100*((y['rate']+v['rate'])/(x['rate']+w['rate'])-1) for x,y,v,w in zip(A,B,D,E)]
        row=dict(c=c,arm=arm,target=A[0]['length'],paired_pct=estimate(gains,c))
        for k,L,R in [('inc',A,E),('test',B,D)]:
            t=L+R
            row[k]=dict(decode=round(st.median(z['rate'] for z in t),2),
              ttft_ms=round(1000*st.median(z['ttft'] for z in t),2),
              prompt_per_ttft=round(st.median(z['prompt']/z['ttft'] for z in t),1),
              gap99_ms=round(pct(sum((z['lat'] for z in t),[]),.99),3),
              chunks=round(st.mean(z['chunks'] for z in t),1),
              batch_wall_tps=round(st.median(aggregate(t[j:j+c]) for j in range(0,24,c)),1))
        row['baseline_drift_pct']=round(100*st.median(w['rate']/x['rate']-1 for x,w in zip(A,E)),2)
        summary.append(row)
    return summary
rows=[]
for c in (1,4):
 for arm in ('S1','S3'):
    rows+=compare(c,arm) or []
json.dump(rows,sys.stdout,indent=2)
