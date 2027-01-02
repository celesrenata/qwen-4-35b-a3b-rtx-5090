"""Replay existing raw jobs and optionally compare a subsequent refine job."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
assert __debug__
runs=Path(sys.argv[1])
base=Path('../../longfix16k')
p28=Path('../../packed-index')
def job(d,name='job'):return runs/(d/(name+'.id')).read_text().strip()
paths={'stock':(job(base)/'shared-base',job(base/'continuation')/'shared-base',job(base/'confirm')/'clean/shared-base',job(base/'distributed')/'clean/shared-base'),
       'protected':(job(base)/'shared-protected',job(base/'continuation')/'shared-protected',job(base/'confirm')/'clean/shared-protected',job(base/'distributed')/'clean/shared-protected')}
def add(label,path,arm):paths[label]=tuple(path/s/arm for s in ['','continuation','clean','distributed'])
add('p28',job(p28,'accuracy'),'shared-packed')
if len(sys.argv)>2:add('refine',Path(sys.argv[2]),'shared-split')
def load(p):return json.loads(p.read_text())
def read(p):return [json.loads(s) for s in p.read_text().splitlines()]
dtype=np.dtype([('pos','<i8'),('target','<i4'),('lp','<f4',(248320,))])
data={}
for suite,folder in enumerate([base,base/'continuation']):
    prompts={k:v for k,v in load(folder/'prompts.json').items() if k.startswith('score')}
    for arm,dirs in paths.items():
        mat=np.memmap(dirs[suite]/'scores.bin',dtype=dtype,mode='r')
        assert np.array_equal(mat['pos'],np.tile(np.arange(16384,16448),7))
        assert np.array_equal(mat['target'],[t for v in prompts.values() for t in v[-64:]])
        data[arm,suite]=mat
def metrics(x,y,suite):
    a,b=data[x,suite],data[y,suite]
    exact=[];same=[];kl=[];delta=[]
    for r,s in zip(a,b):
        t=r['target']
        p,q=r['lp'].astype(float),s['lp'].astype(float)
        u,v=np.exp(p),np.exp(q)
        assert abs(u.sum()-1)<1e-4 and abs(v.sum()-1)<1e-4 and np.isfinite(p+q).all()
        exact.append(r.tobytes()==s.tobytes());same.append(bool(p.argmax()==q.argmax()))
        kl.append(np.sum(u*(p-q))/u.sum()+np.log(v.sum()/u.sum()))
        delta.append(p[t]-q[t])
    def first(bits):return {k:next((i for i in range(64) if not bits[j*64+i]),None) for j,k in enumerate(prompts)}
    return dict(exact=sum(exact),top1=sum(same),mean_kl=float(np.mean(kl)),ppl_ratio=float(np.exp(np.mean(delta))),first_row=first(exact),first_top1=first(same))
def compare(x,y):
    result={suite:metrics(x,y,i) for i,suite in enumerate(['original','continuation'])}
    for i,suite in enumerate(['original','continuation','clean','distributed']):
        a,b=[read(paths[k][i]/'records.jsonl') for k in [x,y]]
        assert [r['case'] for r in a]==[r['case'] for r in b]
        ds={}
        sets=[]
        for r,s in zip(a,b):
            u,v=r['tokens'],s['tokens']
            if u!=v:ds[r['case']]=next((j for j,(t,w) in enumerate(zip(u,v)) if t!=w),min(len(u),len(v)))
            assert r['blocks'].keys()==s['blocks'].keys()
            for k,ids in r['blocks'].items():
                assert len(ids)==len(s['blocks'][k])==512
                sets.append(len(set(ids)&set(s['blocks'][k])))
        if i==0:
            assert len(sets)==4570
            result['sets']=dict(exact=sets.count(512),overlap=float(np.mean(sets)/512))
        if i>=2:result[suite]=dict(total=len(a),same=len(a)-len(ds),first_difference=ds)
    return result
pairs=[('stock','protected'),('protected','p28')]
if 'refine' in paths:pairs.extend((a,'refine') for a in ['protected','p28','stock'])
output={a+'-'+b:compare(a,b) for a,b in pairs}
long=read(p28/'raw/extended/results.jsonl')
controls={'stock':long[4:8],'p28':long[:4],'protected':read(p28/'raw/reference/results.jsonl')}
if 'refine' in paths:controls['refine']=read(Path(sys.argv[2])/'bench/results.jsonl')
for x,y in pairs:
    seq={}
    for a,b in zip(controls[x][1:],controls[y][1:]):
        assert a['n']==b['n'] and len(a['tokens'])==len(b['tokens'])==256
        diffs=[i for i,(u,v) in enumerate(zip(a['tokens'],b['tokens'])) if u!=v]
        seq[a['n']]=dict(same=256-len(diffs),first=diffs[:1])
    assert len(seq)==3
    output[x+'-'+y]['long']=seq
print(json.dumps(output,indent=2))
