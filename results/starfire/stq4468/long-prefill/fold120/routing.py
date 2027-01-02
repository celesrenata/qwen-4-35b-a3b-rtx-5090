import json, pathlib, collections
P=pathlib.Path
for j,cap in [(1,33536),(2,8192)]:
    arrays=[]
    for idx in [j,5-j]:
        arrays.append([list(map(int,l.split())) for l in P(f'tiles{idx}.txt').read_text().splitlines()])
    assert arrays[0]==arrays[1]
    buckets=lambda x:next(k for k in (8,16,24,32,48,64) if x<=k)
    changes=sorted_changes=moved=0
    for _,n,*counts in arrays[0]:
        tails=[x%64 for x in counts if x%64]
        assert len(tails)+sum(x//64 for x in counts)==n
        def transitions(q):return sum(buckets(a)!=buckets(b) for a,b in zip(q,q[1:]))
        changes+=transitions(tails)
        ordered=sorted(tails,reverse=True)
        sorted_changes+=transitions(ordered)
        moved+=sum(a!=b for a,b in zip(tails,ordered))
    print(cap,len(arrays[0]),changes,sorted_changes,moved)
