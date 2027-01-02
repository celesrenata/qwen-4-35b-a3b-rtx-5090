"""Replay the original priority streams and count standalone read opportunities."""
from controlled import *
import collections
root=here.parent/'confidence120'
for name in ['queue16.json','inputs.json','gold.json','policy.py']:
    assert (root/name).read_bytes()==(here/name).read_bytes()
for path in sorted((root/(root/'job.id').read_text().strip()).glob('*-joint/results.jsonl')):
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
trace,=(here.parent/'profile120/split').glob('20*/0-normal/kernels')
names={}
groups=collections.Counter()
ns=collections.Counter()
for line in trace.read_text().splitlines():
    a=line.split()
    if a[0]=='K':names[a[1]]=a[2]
    if a[0]=='P':
        _,g,stage,k,t=a
        if stage not in ('1','3'):continue
        assert 'exl3_pair_bands_v8_dev_kernel' in names[k] and names[k].endswith({'1':'_x32','3':'_x64'}[stage])
        groups[g,stage]+=1
        ns[stage]+=int(t)
assert len(groups)==960 and set(groups.values())=={40}
print('Before confidence stopping, 480 decode groups, 40 layers each. GPU duration totals in ms',dict((k,v/1e6) for k,v in ns.items()))
