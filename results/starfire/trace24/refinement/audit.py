"""First differing committed selection. No comparison beyond a changed input history."""
from records import *
import hashlib,sys,csv
assert __debug__
runs=Path(sys.argv[1])
def digest(x):return hashlib.sha256(x.tobytes()).hexdigest()
prior=json.load(open('../../split24/long-output.json'))
arms=['protected','p28','narrow','refine']
def job(a):return runs/Path('deep.id').read_text().strip()
def compare_sets(left,right):
    x,u=left
    y,v=right
    token=next((i for i in range(256) if u[i]!=v[i]),256)
    checked=changed=0
    first=None
    for k in sorted(x):
        if k[0]>token:break
        s,t=x[k],y[k]
        assert s['pos']==t['pos'] and s['token']==t['token']
        checked+=1
        if np.array_equal(s['ids'][:s['width']],t['ids'][:t['width']]):continue
        if blocks(s)==blocks(t):continue
        changed+=1
        if first is None:first=list(k)
    return dict(first_output=token if token<256 else None,first_selection=first,changed=changed,compared=checked)
def rank(r,block):
    sc=r['scores'][:r['blocks']]
    return dict(score=float(sc[block]),rank=int((sc>sc[block]).sum())+1,tied=int((sc==sc[block]).sum()),selected=block in blocks(r))
report={}
evidence={}
for i,n in enumerate([32768,131072,258048],1):
    records={a:valid(job(a),a,i) for a in arms}
    summary={}
    for arm,(rows,tokens) in records.items():
        if arm!='refine':
            control=prior if arm!='narrow' else json.load(open('../long-output.json'))
            assert tokens==control[str(n)]['tokens'][arm]
        raw,item=load(job(arm),arm,i)
        assert len(raw)%10==0 and len(rows)==2560
        assert set(rows)=={(j,l) for j in range(256) for l in range(3,40,4)}
        # Each retained query's history from the start of its speculative window
        # must be the actual token prefix, including any accepted draft inputs.
        history=[json.load(open('../../packed-index/extended.json'))[i][-1]]+tokens
        for (j,l),r in rows.items():
            assert r['pos']==n-1+j
            start=j-int(r['row'])
            assert start>=0 and all(rows[h,l]['row']==h-start for h in range(start,j+1))
            assert r['token']==history[j]
            assert r['width']==2048+r['cells']%4
            assert r['blocks']==r['cells']//4 and len(blocks(r))==512
            assert np.array_equal(np.sort(r['ids'][2048:r['width']]),np.arange(r['blocks']*4,r['cells']))
        summary[arm]=dict(raw_rows=len(raw),committed=len(rows),tokens=digest(np.array(tokens,dtype='<i4')))
    pairs={x+'-'+y:compare_sets(records[x],records[y]) for x in ['protected','p28'] for y in ['narrow','refine']}
    pairs['protected-p28']=compare_sets(records['protected'],records['p28'])
    events={}
    for arm,(rows,tokens) in records.items():
        evidence[f'{n}_{arm}_sets']=np.array([sorted(blocks(rows[z])) for z in sorted(rows)],dtype='<u2')
    for candidate in ('narrow','refine'):
        first=pairs['protected-'+candidate]['first_selection']
        assert first==pairs['p28-'+candidate]['first_selection']
        if first is None:continue
        k=tuple(first)
        a,b=[records[m][0][k] for m in ['protected',candidate]]
        lost=sorted(blocks(a)-blocks(b))
        gained=sorted(blocks(b)-blocks(a))
        details={}
        for arm in ['protected','p28',candidate]:
            r=records[arm][0][k]
            sc=r['scores'][:r['blocks']]
            assert np.isfinite(sc).all()
            details[arm]=dict(ranks={z:rank(r,z) for z in lost+gained},query_sha256=digest(r['q']),window=int(r['n']),offset=int(r['row']))
            evidence[f'{n}_{candidate}_{arm}_scores']=sc
            evidence[f'{n}_{candidate}_{arm}_query']=r['q']
        events[candidate]=dict(position=int(a['pos']),layer=k[1],step=k[0],input_token=int(a['token']),old=lost,new=gained,scores=details)
    report[n]=dict(pairs=pairs,coverage=summary,events=events)
    print(n,pairs,events,flush=True)
Path('trace-results.json').write_text(json.dumps(report,indent=2))
np.savez_compressed('trace-evidence.npz',**evidence)
