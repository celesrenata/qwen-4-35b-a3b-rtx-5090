"""Compare paired prompt block sets and teacher-forced distributions within each model."""
import json,sys,csv,hashlib
from pathlib import Path
import numpy as np
root=Path(sys.argv[1])
prompts=json.loads(Path('prompts.json').read_text())
dt=np.dtype([('pos','<i8'),('target','<i4'),('lp','<f4',(248320,))])
def records(arm):
    rows=[json.loads(s) for s in (root/arm/'records.jsonl').open()]
    assert [r['case'] for r in rows]==list(prompts)
    return rows
def matrix(arm):
    m=np.memmap(root/arm/'scores.bin',dtype=dt,mode='r')
    assert np.array_equal(m['pos'],np.tile(np.arange(16384,16448),7))
    assert np.array_equal(m['target'],[i for k,v in prompts.items() if k.startswith('score') for i in v[-64:]])
    return m
def compare(arm):
    base=arm.split('-')[0]+'-base'
    a,b=matrix(base),matrix(arm)
    if arm in ('nv-base','nv-e4') and len(sys.argv)>2:
        prev=np.memmap(Path(sys.argv[2])/('fp1.bin' if arm==base else 'byte1.bin'),dtype=dt,mode='r')
        print(arm,'previous identical rows',sum(x.tobytes()==y.tobytes() for x,y in zip(a if arm==base else b,prev[320:].reshape(7,192)[:,128:].flat)))
    rows=[]
    for x,y in zip(a,b):
        t=x['target']
        p,q=x['lp'].astype(float),y['lp'].astype(float)
        u,v=np.exp(p),np.exp(q)
        assert abs(u.sum()-1)<1e-4 and abs(v.sum()-1)<1e-4 and np.isfinite(p+q).all()
        rows.append([x.tobytes()==y.tobytes(),p.argmax()==q.argmax(),np.sum(u*(p-q))/u.sum()+np.log(v.sum()/u.sum()),q[t]*-1+p[t]])
    vals=np.array(rows)
    with open(arm+'.csv','w') as f:
        w=csv.writer(f)
        w.writerow(['case','layer','position','common'])
        for x,y in zip(records(base),records(arm)):
            assert x['blocks'].keys()==y['blocks'].keys()
            for k,ids in x['blocks'].items():
                other=y['blocks'][k]
                assert len(set(ids))==len(set(other))==512
                w.writerow([x['case'],*k.split(':'),len(set(ids).intersection(other))])
    result=dict(exact=int(vals[:,0].sum()),top1=int(vals[:,1].sum()),kl=vals[:,2].mean(),ratio=np.exp(vals[:,3].mean()),by_stream=dict(zip(list(prompts)[:7],np.exp(vals[:,3].reshape(7,64).mean(1)))))
    for file in ['scores.bin','records.jsonl']:
        with (root/arm/file).open('rb') as f:result[file]=hashlib.file_digest(f,'sha256').hexdigest()
    with open(arm+'.csv') as f:cells=list(csv.reader(f))[1:]
    for task in ['score','fetch','code']:
        for layer in ['first','later','all']:
            z=[int(c) for n,l,p,c in cells if n.startswith(task) and 16368<=int(p)<16384 and (layer=='all' or (l=='0')==(layer=='first'))]
            assert len(z)==(7 if task=='score' else 9)*(16 if task=='score' else 15)*dict(first=1,later=9,all=10)[layer]
            result[task+'-'+layer]=dict(count=len(z),overlap=np.mean(z)/512,exact=z.count(512))
    Path(arm+'.metrics.json').write_text(json.dumps(result,indent=2))
    print(arm,*(round(result[k],6) for k in ['exact','top1','kl','ratio']),*(round(result['score-'+l]['overlap'],5) for l in ['first','later','all']),flush=True)
if __name__=='__main__':
    for arm in sys.argv[3:] or sorted(p.name for p in root.glob('*-*') if p.is_dir()):compare(arm)
