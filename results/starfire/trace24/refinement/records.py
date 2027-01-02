import numpy as np
import json
from pathlib import Path
dtype=np.dtype([(x,'<i4') for x in 'pos layer token n row width blocks cells'.split()]+[('ids','<i4',2052),('q','<f4',512),('scores','<f4',65000)])
def load(root,arm,i):
    path=Path(root)/'bench'
    data=np.memmap(path/arm/f'{i}.bin',dtype=dtype,mode='r')
    lines=[json.loads(l) for l in (path/'results.jsonl').read_text().splitlines()]
    item,=[r for r in lines if r['label'].split('-')[-1]==arm and r['idx']==i]
    return data,item
def valid(root,arm,i):
    d,r=load(root,arm,i)
    n=r['n']
    assert len(r['tokens'])==256
    expected=[json.load(open('../../packed-index/extended.json'))[i][-1]]+r['tokens']
    latest={}
    for x in d:
        j=int(x['pos'])-n+1
        if 0<=j<256:latest[j,int(x['layer'])]=x
    assert len(latest)==2560
    for (j,l),x in latest.items():
        assert x['token']==expected[j],(j,l,x['token'],expected[j])
        assert x['cells']==x['pos']+1 and x['width']==2048+x['cells']%4
    return latest,r['tokens']
def blocks(x):
    ids=x['ids'][:x['width']]
    a=ids[ids<x['blocks']*4].reshape(512,4)
    assert np.all(a==a[:,:1]+np.arange(4))
    return set(map(int,a[:,0]//4))
def compare(a,b):
    x,u=a;y,v=b
    first=next((j for j in range(256) if u[j]!=v[j]),256)
    print('token',first)
    for k in sorted(x):
        if k[0]>first:break
        s,t=x[k],y[k]
        if np.array_equal(s['ids'][:s['width']],t['ids'][:t['width']]):continue
        A,B=blocks(s),blocks(t)
        if A==B:continue
        print('selection',k,'pos',s['pos'],'same q',np.array_equal(s['q'],t['q']),'swap',len(A-B),'windows',s['row'],t['row'],s['n'],t['n'])
        for z in sorted(A^B)[:6]:print(z,z in A,s['scores'][z],t['scores'][z])
        return
    print('no selection change')
