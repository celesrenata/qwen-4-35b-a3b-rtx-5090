"""Replay the original priority streams and count standalone read opportunities."""
from controlled import *
import collections
root=here.parent/'shared120'
for name in ['queue16.json','inputs.json','gold.json','policy.py']:
    assert (root/name).read_bytes()==(here/name).read_bytes()
for path in sorted((root/(root/'job.id').read_text().strip()).glob('[0-7]-*/results.jsonl')):
    source=iter((path.parent/'messages').read_text().splitlines())
    while not next(source).startswith('READY '):pass
    for j,row in enumerate(map(json.loads,path.read_text().splitlines())):
        c=row['clients']
        if j%2==0:
            for n in (64,96):
                drive(KEYS[:c],c,'wave',n,lambda *a:None,lambda:next(source).split())
        # Reuse recorded dispatch timestamps in original order.
        byid=sorted(row['requests'],key=lambda x:x['id'])
        index=[0]
        def clock():
            return byid[min(index[0],127)]['sent'] if index[0]>=0 else 0
        def send(*args):index[0]+=1
        index[0]=-1
        def tick():
            if index[0]<0:
                index[0]=0
                return 0
            return clock()
        replay=drive(KEYS,c,row['mode'],256,send,lambda:next(source).split(),tick)
        for a,b in zip(replay['requests'],row['requests'],strict=True):
            assert all(a[k]==b[k] for k in ['item','slot','done','tokens'])
        if c==16 and row['mode']=='priority':
            for r in byid:r['reserved']=r['sent']
            check(row)
            for size in [132,425]:
                samples=[x for x in byid[16:] if len(prompts[x['key']])==size]
                print(path.parent.name,size,len(samples),'refills, summed admission ms',round(sum(x['adm']-x['sent'] for x in samples)*1000,1))
