import json,hashlib,sys,pathlib,itertools,statistics
def load(p):return [json.loads(x) for x in open(p)]
old=pathlib.Path('../S0.12/data')
refs=[load(old/f'c4_incumbent_{l}.jsonl')[:12] for l in 'ab']
arms={}
for p in sorted(pathlib.Path('data').glob('c4_*.jsonl')):
    rows=load(p)
    if len(rows)!=12:continue
    for i,r in enumerate(rows):
        assert i==r['i'] and r['prompt']==refs[0][i]['prompt'] and len(r['tokens'])==256
        assert hashlib.sha256(b''.join(bytes.fromhex(t[0]) for t in r['tokens'])).hexdigest()==r['sha']
    k=p.stem[3:];arms[k]=rows
    print(k,'prior matches',*[sum(x['sha']==y['sha'] for x,y in zip(rows,ref)) for ref in refs])
def contrast(a,b):
    if not (a in arms and b in arms):return
    ds=[]
    for i,(x,y) in enumerate(zip(arms[a],arms[b])):
        for j,(l,r) in enumerate(zip(x['tokens'],y['tokens'])):
            if l[0]!=r[0]:
                def gap(t):
                    v=t[2];return round(v[0][1]-v[1][1],5) if len(v)>=2 else None
                ds.append([i,j+1,gap(l),gap(r)])
                break
    print(a,b,'differences',len(ds),ds)
for k in ('native','spec'):
    contrast(k+'_fwd',k+'_again');contrast(k+'_fwd',k+'_rev')
for k in ('fwd','rev','again'):contrast('native_'+k,'spec_'+k)
import re,csv
def slots(path,rows):
    lines=re.findall(r's(\d+) done +pp=(\d+)/(\d+)c .*?tg=(\d+) .*?end=(\w+)',path.read_text())[4:16]
    assert len(lines)==12
    out=[]
    for i,r in enumerate(rows):
        m=[t for t in lines[i//4*4:i//4*4+4] if int(t[1])==r['prompt']]
        assert len(m)==1 and m[0][2:]==('0','256','length') and r.get('n',r.get('count'))==256 and r['finish']=='length'
        out.append(m[0][0])
    return ''.join(out)
for i,k in enumerate('ab'):print(k,slots(old/f'c4_incumbent_{k}.log',refs[i]))
for k,v in arms.items():
    order=sorted(v,key=lambda r:r['start'])
    print(k,slots(pathlib.Path(f'data/c4_{k}.log'),v),'order',''.join(str(r['i']%4) for r in order))
    if 'spec_fwd' in arms:
        print('changed first token logprobs', [i for i,r in enumerate(v) if r['tokens'][0]!=arms['spec_fwd'][i]['tokens'][0]])
ts=list(csv.reader(open('data/telemetry.csv'),skipinitialspace=True))
print('samples',len(ts),'peak MiB',max(int(r[-1]) for r in ts),'peak C',max(float(r[3]) for r in ts),'thermal flags',sum(r[6:8]!=['Not Active']*2 for r in ts))
for k,v in arms.items():
    pairs=[(a,b) for r,s in zip(arms['spec_fwd'],v) for a,b in zip(r['tokens'],s['tokens'])]
    print(k,'different token bytes',sum(a[0]!=b[0] for a,b in pairs),'different records',sum(a!=b for a,b in pairs),'max logprob delta',max(abs(a[1]-b[1]) for a,b in pairs))
    assert all(len(a[2])==2 and a[0]==a[2][0][0] for a,b in pairs)
print('smallest gaps',sorted((round(t[2][0][1]-t[2][1][1],6),i,j+1) for i,r in enumerate(arms['spec_fwd']) for j,t in enumerate(r['tokens']))[:6])
profiles=[json.loads(l[8:]) for l in open('data/stderr') if l.startswith('profile ')]
assert len(profiles)==12 and len(arms)==6
for i,k in enumerate(['spec_fwd','native_fwd','native_rev','spec_rev','native_again','spec_again']):
    p,q=profiles[2*i:2*i+2]
    print(k,p['arena_mib'],p['expert_slots'],p['spec'])
    assert p['arena_mib']==q['arena_mib'] and p['expert_slots']==q['expert_slots']==10240
    assert p['spec']==q['spec']==(1 if k.startswith('native') else 8)
    assert all(len(t[2])==2 and t[0]==t[2][0][0] for r in arms[k] for t in r['tokens'])
