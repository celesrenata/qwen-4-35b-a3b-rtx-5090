"""Counterfactual prefix cuts on logged greedy neural proposals."""
from pathlib import Path
import json,sys,math
def traces():
    folder,=Path('../adaptive120').glob('20*adaptneural/5-16-adaptive')
    lines=(folder/'draft.log').read_text().splitlines()
    starts=[i for i,l in enumerate(lines) if l.startswith('R ')]+[len(lines)]
    cur=0
    for r in map(json.loads,(folder/'results.jsonl').read_text().splitlines()):
        n=len(r['keys'])
        chunk=lines[starts[cur]:starts[cur+n]]
        cur+=n
        if n!=16 or r['trial']<0:continue
        slot=None
        for l in chunk:
            z=l.split()
            if z[0]=='A':slot=int(z[1])
            if z[0]!='W':continue
            t,a,lookup=map(int,z[1:4])
            if t>1 and not lookup:
                probs=list(map(float,z[7:]))
                assert slot!=None and 0<=a<t and len(probs)==t-1 and all(0<=p<=1 for p in probs)
                yield r['keys'][slot],a,probs
            slot=None
    assert cur==len(starts)-1

def score(samples,rule):
    method,cut,floor=rule
    saved=lost=total=accepted=affected=0
    for key,a,probs in samples:
        total+=len(probs)
        accepted+=a
        p=1
        for j,x in enumerate(probs):
            p=p*x if method=='joint' else x
            if j>=floor and p<cut:
                saved+=len(probs)-j
                lost+=max(0,a-j)
                affected+=1
                break
    return saved,lost,affected,total,accepted
if __name__=='__main__':
    data=list(traces())
    subsets={k:[row for row in data if row[0].startswith(k)] for k in ['code','edit','repeat']}
    for subset,rem in [('train',(0,1)),('held',(2,3))]:
        subsets[subset]=[x for x in subsets['code'] if int(x[0][4:])%4 in rem]
    def grid():
        for method in ['joint','point']:
            for cut in range(5,96,5):
                for floor in [0,1,2,3]:
                    rule=method,cut/100,floor
                    s,l,n,t,a=score(subsets['train'],rule)
                    yield (.40*s-l,rule,s,l,n,t,a)
    if len(sys.argv)==1:
        for row in sorted(grid(),reverse=True):print(*row)
    else:
        for method,cut,floor in json.loads(Path('choices.json').read_text()):
            for k in ['train','held','edit','repeat']:
                s,l,n,t,a=score(subsets[k],(method,cut,floor))
                print(method,cut,floor,k,s,l,n,t,a,round(.40*s-l,1))
