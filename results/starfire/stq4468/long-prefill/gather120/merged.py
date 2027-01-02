import collections,csv,sys,re,gzip,json
from pathlib import Path
from compare import read,stage
def group(n):
    if "stq_relay" in n:return "Relay"
    if "stq_whole_grid" in n:return "Gate"
    for sub,k in [('split_d_nvfp4','QSA'),('qsa_select_cu','Selection'),('qsa_topk_part','Selection'),('gdn_prompt','GDN'),('moe_combine_kernel','Combine'),('hc_read_kernel','HC'),('gr_up_mix_q_kernel','Mix'),('h_to_f_kernel','Widen'),('fp8_a8_tma','FP8')]:
        if sub in n:return k
    k=stage(n)
    return {'Gate/up':'Gate','Intermediate':'Mid','INT8 GEMM':'INT8','QSA union':'QSAOther'}.get(k,k)
def trace(p):
    prompt=read(p)['Prompt']
    names={int(k):v for k,v in (l.split() for l in (p/'kernels.txt.names').read_text().splitlines())}
    labels={k:group(v) for k,v in names.items()}
    with gzip.open(p/'kernels.txt.trace.gz') as f:events=sorted(tuple(map(int,l.split())) for l in f)
    counts=collections.Counter()
    totals=collections.Counter()
    end=busy=0
    for s,e,st,k,*_ in events:
        counts[k]+=1;totals[k]+=e-s
        busy+=max(0,e-max(s,end));end=max(end,e)
    assert int((p/'kernels.txt.busy').read_text())==busy
    assert {names[k]:(counts[k],totals[k]) for k in counts}=={n:(int(c),int(t)) for c,t,n in (l.split() for l in (p/'kernels.txt').read_text().splitlines()[1:])}
    q=[a[4] for a in events if labels[a[3]]=='QSA']
    assert len(q)%10==0 and all(len(set(q[i:i+10]))==1 for i in range(0,len(q),10))
    sizes=q[::10]
    idx=[(i,a[4]) for i,a in enumerate(events) if 'hc_read_kernelILb0' in names[a[3]]]
    starts=[]
    for t in sizes:
        starts.append(idx[0][0])
        rows=0
        while rows<2*t:rows+=idx.pop(0)[1]
        assert rows==2*t
    assert not idx
    first=len(sizes)
    while sum(sizes[first:])<66616:first-=1;assert first>=0
    assert sum(sizes[first:])==66616
    out=[]
    for i in range(first,len(sizes)):
        chunk=events[starts[i]:starts[i+1] if i+1<len(starts) else len(events)]
        ns=collections.Counter();calls=collections.Counter()
        for s,e,st,k,x,y,z,c in chunk:
            tag=labels[k]
            ns[tag]+=e-s;calls[tag]+=1
        assert calls['QSA']==10 and calls['Down']<=calls['Gate']<=2*calls['Down'] and calls['Gate']+calls['Relay']>0
        v={k:ns[k]/1e6 for k in 'QSA Selection GDN HC Mix Combine Widen Input Gate Mid Down FP8 INT8 Relay'.split()}
        v.update(rows=sizes[i],gates=calls['Gate']+calls['Relay'],relays=calls['Relay'],combines=calls['Combine'],widens=calls['Widen'])
        out.append(v)
    return out,prompt
def summary(p):
    chunks,prompt=trace(p)
    v={k:sum(r[k] for r in chunks) for k in chunks[0]}
    return dict(v,prompt=prompt)
if __name__=='__main__':
    for a in sys.argv[1:]:
        d=summary(Path(a))
        print(Path(a).name,' '.join('%s=%.2f'%(k,v) for k,v in d.items()))
