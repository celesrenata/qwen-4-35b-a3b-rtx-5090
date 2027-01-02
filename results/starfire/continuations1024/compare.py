"""Recompute the paired report from the archived trajectory data."""
import json,lzma,hashlib,sys
from pathlib import Path
import numpy as np
assert __debug__
prior=Path('../trace24/refinement')
old=json.loads((prior/'long-output.json').read_text())
oldsets=np.load(prior/'trace-evidence.npz')
meta=json.load(open('manifest.json'))
data=json.loads(lzma.decompress(Path('prompts.json.xz').read_bytes()))
assert data[:4]==json.load(open('../packed-index/extended.json'))
assert [hashlib.sha256(json.dumps(p).encode()).hexdigest() for p in data]==meta['hashes']
arms=['protected','p28','refine']
def first(a,b):
    return next((j for j,(x,y) in enumerate(zip(a,b)) if x!=y),min(len(a),len(b)) if len(a)!=len(b) else None)
def event(j,a,b,eq,n):
    if j is None:return None
    j=int(j)
    return dict(step=j//10,layer=j%10*4+3,position=n-1+j//10,same_query=bool(eq[j]),
                lost=sorted(map(int,set(a[j])-set(b[j]))),gained=sorted(map(int,set(b[j])-set(a[j]))))
def compare(x,y,n):
    a,u,q=x
    b,v,r=y
    token=first(u,v)
    limit=min(len(u),len(v),token+1 if token!=None else len(u))*10
    ids=np.flatnonzero(np.any(a[:limit]!=b[:limit],axis=1))
    eq=q[:limit]==r[:limit]
    identical=ids[eq[ids]]
    changed=[event(j,a,b,eq,n) for j in identical]
    return dict(same_positions=sum(i==j for i,j in zip(u,v)),first_token=token,first_selection=event(ids[0] if len(ids) else None,a,b,eq,n),
        compared=limit,changed=len(ids),same_queries=int(eq.sum()),changed_on_identical_queries=changed,
        changes_before_256=int((ids<2560).sum()),first_change_after_256=next((event(j,a,b,eq,n) for j in ids if j>=2560),None))
def main():
    logs=list(map(json.loads,open(sys.argv[1] if len(sys.argv)>1 else 'results.jsonl')))
    partial=len(sys.argv)>1
    assert partial or len(logs)==24
    assert all(r['cmd'][1:]==logs[0]['cmd'][1:] and r['cap']==262144 and r['n']==len(data[r['idx']]) for r in logs)
    report={}
    for i in range(2,8):
        name=meta['labels'][i]
        n=len(data[i])
        cases={}
        rows={}
        for arm in arms:
            f=Path(f'evidence/{arm}-{i}.npz')
            if partial and not f.exists():continue
            row,=[r for r in logs if r['idx']==i and r['label'].endswith('-'+arm)]
            t=row['tokens']
            d=np.load(f)
            a=d['sets']
            q=d['query']
            assert list(d['inputs'])==[data[i][-1]]+t[:-1]
            assert a.shape==(len(t)*10,512) and len(q)==len(a)
            assert np.all(a[:,1:]>a[:,:-1]) and np.all(a[:,-1]<(n+np.arange(len(a))//10)//4)
            cases[arm]=(a,t,q)
            entry=dict(tokens=len(t),stop=row['done'][5])
            if i<4:
                entry['prefix_tokens']=t[:256]==old[str(n)]['tokens'][arm]
                entry['prefix_selections']=np.array_equal(a[:2560],oldsets[str(n)+'_'+arm+'_sets'])
            else:
                target=meta['targets'][name]['reference']
                entry['source_prefix']=first(t,target) if t!=target else len(t)
            rows[arm]=entry
        pairs={a+'-'+b:compare(cases[a],cases[b],n) for a,b in [('protected','p28'),('protected','refine'),('p28','refine')] if a in cases and b in cases}
        report[name]=dict(n=n,runs=rows,pairs=pairs)
        print(name,[(k,v['first_token'],v['same_positions'],v['changed'],v['compared'],len(v['changed_on_identical_queries'])) for k,v in pairs.items()])
    if not partial:Path('report.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
