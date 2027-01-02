from pathlib import Path
from collections import Counter,defaultdict
from statistics import mean
import json
assert __debug__
def load(root):
    row=json.loads((root/'results.jsonl').read_text())
    requests=sorted(row['requests'],key=lambda x:x['id'])
    c=Counter(wall=row['elapsed']*1e9)
    per=defaultdict(Counter)
    phases={}
    counts=defaultdict(Counter)
    for line in (root/'groups').read_text().splitlines():
        op,*fields=line.split()
        v=list(map(int,fields))
        if op=='G':
            g,n,d,a,b,e,f,h=v
            assert a<=b<=e<=f<=h and g==len(phases)+1
            phases[g]=n
            c.update(groups=1,full=int(n==16),verify=b-a,accept=e-b,commit=f-e,draft=h-f,passes=int(d>0),draftslots=d)
            if n==16:c.update(fullverify=b-a,fulldraft=h-f)
        else:
            gid,slot,i,pos,read,lookup,orig,t,acc,keep,want=v
            r=requests[i]
            assert gid==g and r['slot']==slot and 1<=t<=orig and keep<=t
            if read:
                c['fold']+=t
                continue
            assert 0<=acc<t and keep==min(256-pos,1+acc)
            assert (pos==counts[i]['emit'] or (counts[i]['emit']==0 and pos==1))
            counts[i].update(off=t-1,acc=acc,windows=1)
            counts[i]['emit']=pos+keep
            available=min(t-1,255-pos)
            stats=dict(windows=1,offer=t-1,acc=acc,reject=t-1-acc,skip=orig-t,
                       usable_rej=max(0,available-acc),tail=t-keep-max(0,available-acc),emitted=keep)
            c.update(stats)
            per[r['key'].rstrip('0123456789')].update(stats)
            per['lookup' if lookup else 'neural'].update(stats)
    assert len(counts)==128
    for i,r in enumerate(requests):
        stats=counts[i]
        assert stats['emit']==256 and list(map(int,r['done'][5:8]))==[stats[k] for k in ('acc','off','windows')]
    names={}
    totals=Counter()
    check=Counter()
    launches=Counter()
    for l in (root/'kernels').read_text().splitlines():
        tag,*args=l.split()
        if tag=='#':
            assert args[:2]==['0','0']
        elif tag=='K':
            names[int(args[0])]=args[1]
        elif tag=='G':
            ident,calls,ns=map(int,args)
            group,phase=divmod(ident,10)
            assert group in phases
            check[phase]+=ns
        elif tag=='N':
            phase,k,calls,ns=map(int,args)
            name=names[k]
            totals[phase]+=ns
            if phase==1:
                if 'exl3_pair_' in name:
                    c['pair']+=ns
                    c['paircalls']+=calls
                elif 'exl3_' in name:c['transform']+=ns
            if phase==4:
                if 'commit' in name:c['deferred']+=ns
                else:c['draftgpu']+=ns
                if 'q8_a16' in name:c['q8']+=ns
                if 'head_topk' in name:c['head']+=ns
        elif tag=='P':
            g,stage,k,ns=map(int,args)
            assert stage in (1,3) and names[k].endswith('_x32' if stage==1 and 'bands' in names[k] else '_x64')
            launches[g,stage]+=1
            c['gu' if stage==1 else 'down']+=ns
        elif tag=='B':
            c['busy'+args[0]]=int(args[1])
        else:raise RuntimeError(l)
    assert check==totals and c['paircalls']==80*c['groups']
    c['verifygpu']=totals[1]
    if launches:
        assert c['gu']+c['down']==c['pair']
        assert all(launches[g,s]==40 for g in phases for s in (1,3))
    return c,per
def runs(folder):
    p=Path(folder)
    root=p/(p/'job.id').read_text().strip()
    return [load(f) for f in sorted(root.glob('*-*')) if f.is_dir()]
def report():
    main=runs('.')
    split=runs('split')
    assert len(main)==4 and len(split)==2
    assert main[0][1]==main[3][1]==split[0][1]
    assert main[1][1]==main[2][1]==split[1][1]
    normal,oracle=[{k:mean([main[a][0][k],main[b][0][k]]) for k in main[a][0]} for a,b in [(0,3),(1,2)]]
    print('# 16-slot priority profile')
    print('\nOne queue contains 128 requests and 32,768 output tokens. Values below are mean milliseconds per queue for the two mirrored observations of each mode. Positive savings favour the oracle.\n')
    print('| Host interval | Normal | Oracle | Saved | Share of normal wall |')
    print('|---|---:|---:|---:|---:|')
    def value(k,x):
        if k=='other':return x['wall']-sum(x[t] for t in ('verify','accept','commit','draft'))
        return x[k]
    for k,label in [('verify','Target verification including folded prompt rows'),('accept','Acceptance and setup'),('commit','Commit submission'),('draft','Emission, draft and result handling'),('other','Remaining wall time including standalone prefill'),('wall','End to end')]:
        a,b=value(k,normal),value(k,oracle)
        print(f"| {label} | {a/1e6:.2f} | {b/1e6:.2f} | {(a-b)/1e6:.2f} | {100*a/normal['wall']:.2f}% |")
    print('\n| Order | Wall ms | Verification ms | Draft interval ms | Output t/s |')
    print('|---|---:|---:|---:|---:|')
    for name,(c,_) in zip(['Normal A','Oracle A','Oracle B','Normal B'],main):
        print(f"| {name} | {c['wall']/1e6:.2f} | {c['verify']/1e6:.2f} | {c['draft']/1e6:.2f} | {32768e9/c['wall']:.1f} |")
    print('\n## Summed kernel durations in ms\n')
    print('| Activity | Normal | Oracle | Difference |')
    print('|---|---:|---:|---:|')
    for k,label in [('verifygpu','All verification kernels'),('pair','Routed gate/up and down'),('transform','Expert input, middle, output and copy'),('draftgpu','Draft interval excluding commit kernels'),('q8','Including Q8 A16 MMA'),('head','Including head top-k'),('deferred','Concurrent commit kernels in draft interval')]:
        a,b=normal[k],oracle[k]
        print(f'| {label} | {a/1e6:.2f} | {b/1e6:.2f} | {(a-b)/1e6:.2f} |')
    print('\nSeparate projection trace, one observation per mode. The final two rows count overlapping kernel time once by start phase.\n')
    print('| Activity | Normal ms | Oracle ms | Difference ms |')
    print('|---|---:|---:|---:|')
    for k,label in [('gu','Gate/up'),('down','Down'),('pair','Combined projection'),('busy1','Verification GPU union'),('busy4','Draft interval GPU union including commits')]:
        a,b=[s[0][k] for s in split]
        print(f'| {label} | {a/1e6:.2f} | {b/1e6:.2f} | {(a-b)/1e6:.2f} |')
    print('\n## Normal run draft accounting\n')
    print('| Slice | Windows | Offered | Accepted | Acceptance | Rejected | Rejected within budget |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for label,c in [('All',main[0][0]),*main[0][1].items()]:
        print(f"| {label} | {c['windows']} | {c['offer']} | {c['acc']} | {100*c['acc']/c['offer']:.2f}% | {c['reject']} | {c['usable_rej']} |")
    print('\nNeural and lookup are an alternative partition by window source. The initial admission token can be outside the grouped verifier.\n')
    for label,c in [('Normal',normal),('Oracle',oracle)]:
        print(f"- {label} used {c['groups']} verifier groups, {c['full']} at 16 active slots and {c['passes']} nonempty draft calls. At full occupancy the mean verification interval was {c['fullverify']/c['full']/1e6:.3f} ms and the draft interval was {c['fulldraft']/c['full']/1e6:.3f} ms per group. {c['fold']} input rows were folded. {c['skip']} proposed rows were trimmed before verification.")
if __name__=='__main__':report()
