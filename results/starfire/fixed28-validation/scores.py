"""Check full-vocabulary score arrays, dump row metrics and summarize sampled prefill IDs."""
import sys,hashlib,json,lzma,csv,math
from pathlib import Path
import numpy as np
assert __debug__
root=Path(sys.argv[1])
v=Path('../longfix16k')
arms=['fp32','fixed']
dt=np.dtype([('pos','<i8'),('target','<i4'),('lp','<f4',(248320,))])
def digest(f):
    with f.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def load(f):return json.loads(f.read_text())
def records(d):return list(map(json.loads,(d/'records.jsonl').read_text().splitlines()))
for name in sys.argv[2:]:
    assert name in ('original','continuation')
    s='' if name=='original' else name
    dirs=[root/s/('shared-'+a) for a in arms]
    prompts=load(v/s/'prompts.json')
    scored={k:r for k,r in prompts.items() if k.startswith('score-')}
    matrices=[]
    h={}
    for arm,d in zip(arms,dirs):
        cmd=load(d/'command.json')[1:-1]
        if not matrices:flags=cmd
        assert cmd==flags
        f=d/'scores.bin'
        mat=np.memmap(f,dtype=dt,mode='r')
        assert np.array_equal(mat['pos'],np.tile(np.arange(16384,16448),7))
        assert np.array_equal(mat['target'],[t for r in scored.values() for t in r[-64:]])
        matrices.append(mat)
        h[arm]=digest(f)
    Path(name+'-hashes.json').write_text(json.dumps(h,indent=2))
    with open(name+'.csv','w') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow('case step pos target fp32_top fixed_top fp32_nll fixed_nll exact kl max_abs'.split())
        for i,(x,y) in enumerate(zip(*matrices)):
            a=x['lp'].astype(float);b=y['lp'].astype(float)
            same=x.tobytes()==y.tobytes()
            p=np.exp(a);q=np.exp(b)
            assert abs(p.sum()-1)<1e-4 and abs(q.sum()-1)<1e-4
            kl=0 if same else np.sum(p*(a-b))/p.sum()+np.log(q.sum()/p.sum())
            t=x['target']
            writer.writerow([list(scored)[i//64],i%64,x['pos'],t,a.argmax(),b.argmax(),-a[t],-b[t],int(same),kl,np.max(np.abs(a-b))])
    rows=list(csv.DictReader(open(name+'.csv')))
    print(name,'exact',sum(int(r['exact']) for r in rows),'top-1',sum(r['fp32_top']==r['fixed_top'] for r in rows),'KL',np.mean([float(r['kl']) for r in rows]),flush=True)
    if name!='original':continue
    compares=[];archive={}
    for arm,d in zip(arms,dirs):
        records_arm=records(d)
        assert [r['case'] for r in records_arm]==list(prompts)
        archive[arm]=records_arm
    for a,b in zip(*archive.values()):
        assert a['case']==b['case'] and a['blocks'].keys()==b['blocks'].keys()
        for k in a['blocks']:
            g,h=a['blocks'][k],b['blocks'][k]
            assert len(g)==len(h)==len(set(g))==len(set(h))==512
            compares.append(len(set(g)&set(h)))
    assert len(compares)==4570
    with lzma.open('raw/sampled.json.xz','wt',preset=2) as f:json.dump(archive,f,separators=(',',':'))
    print('prefill',compares.count(512),len(compares),'min',min(compares),flush=True)
