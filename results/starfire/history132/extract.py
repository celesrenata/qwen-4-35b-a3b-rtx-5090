"""Recover committed selection sets and hash the query bits, excluding rejected drafts."""
import hashlib,json,lzma,sys,time
from pathlib import Path
import numpy as np
assert __debug__
root=Path(sys.argv[1])/'bench'
prompts=json.loads(lzma.decompress(Path('../continuations1024/prompts.json.xz').read_bytes()))
dtype=np.dtype([(x,'<i4') for x in 'pos layer token n row width blocks cells'.split()]+[('ids','<i4',2052),('q','<f4',512)])
folder=Path('evidence')
folder.mkdir(exist_ok=True)
def recover(arm,i,item):
    raw=np.memmap(root/arm/f'{i}.bin',dtype=dtype,mode='r')
    n=len(prompts[i])
    tokens=item['tokens']
    steps=len(tokens)
    assert n==item['n'] and 0<steps<=1024 and len(raw)%10==0
    latest={(int(x['pos'])-n+1,int(x['layer'])):j for j,x in enumerate(raw) if n-1<=x['pos']<n-1+steps}
    assert len(latest)==steps*10,(i,len(latest),steps,len(raw))
    rows=raw[[latest[j,l] for j in range(steps) for l in range(3,40,4)]]
    expected=np.repeat([prompts[i][-1]]+tokens[:-1],10)
    assert np.array_equal(rows['token'],expected)
    assert np.all(rows['cells']==rows['pos']+1)
    assert np.all(rows['blocks']==rows['cells']//4)
    assert np.all(rows['width']==2048+rows['cells']%4)
    assert np.all(rows['blocks']<65536)
    for j,row in enumerate(rows):
        offset=int(row['row'])
        assert 0<=offset<row['n'] and j>=10*offset
        assert all(rows[j-10*k]['row']==offset-k for k in range(offset+1))
    ids=rows['ids']
    block_ids=np.empty((len(rows),512),dtype='<u2')
    for tail in range(4):
        mask=rows['cells']%4==tail
        v=np.sort(ids[mask,:2048+tail],axis=1)
        assert np.all(v[:,2048:]==4*rows['blocks'][mask,None]+np.arange(tail))
        assert np.all(np.diff(v,axis=1)>0) and np.all(v[:,0]>=0)
        assert np.all(v[:,2047]<4*rows['blocks'][mask])
        a=v[:,:2048].reshape(-1,512,4)
        assert np.all(a[:,:,0]%4==0) and np.all(a==a[:,:,:1]+np.arange(4))
        block_ids[mask]=a[:,:,0]//4
    query=np.array([hashlib.sha256(q.tobytes()).digest() for q in rows['q']],dtype='V32')
    np.savez_compressed(folder/f'{arm}-{i}.npz',sets=block_ids,query=query,inputs=expected[::10],raw=len(raw))
    print(arm,i,steps,'committed',len(rows),'raw',len(raw),flush=True)
from windows import windows
from read import get
while not (root/'results.jsonl').exists():time.sleep(2)
for arm in sys.argv[2:]:
    while True:
        lines=(root/'results.jsonl').read_text().splitlines()
        items=[json.loads(l) for l in lines if l.endswith('}')]
        match=[x for x in items if x['label'].endswith('-'+arm) and x['idx']==3]
        if match:break
        if 'exit ' in (root.parent/'progress.log').read_text():raise RuntimeError(arm)
        time.sleep(2)
    z,sc,rows=get(root,arm)
    np.savez_compressed(folder/f'{arm}.npz',focus=z,scores=sc,rows=rows)
    (folder/(arm+'.json')).write_text(json.dumps(windows(root,arm)))
    recover(arm,3,match[0])
