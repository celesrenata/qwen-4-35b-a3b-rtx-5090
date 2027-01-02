"""Collect per-position evidence from completed, paired 16K score files."""
import sys, json, hashlib, csv
from pathlib import Path
import numpy as np
assert __debug__
v=Path('../../longfix16k')
p=Path('../../packed-index')
runs=Path(sys.argv[1])
def data(folder,name='job'):
    return runs/(folder/(name+'.id')).read_text().strip()
def digest(f):
    with f.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
dt=np.dtype([('pos','<i8'),('target','<i4'),('lp','<f4',(248320,))])
for name in sys.argv[2:]:
    assert name in ('original','continuation')
    suffix='' if name=='original' else name
    d=v/suffix
    origins={'stock':data(d)/'shared-base','protected':data(d)/'shared-protected',
             'p28':data(p,'accuracy')/suffix/'shared-packed','refine':data(Path('.'))/suffix/'shared-split'}
    matrices={}
    hashes={}
    prompts={k:r for k,r in json.loads((d/'prompts.json').read_text()).items() if k.startswith('score-')}
    cmd=None
    for label,path in origins.items():
        args=json.loads((path/'command.json').read_text())[1:-1]
        if cmd is None:cmd=args
        assert args==cmd
        f=path/'scores.bin'
        mat=np.memmap(f,dtype=dt,mode='r')
        assert np.array_equal(mat['pos'],np.tile(np.arange(16384,16448),7))
        assert np.array_equal(mat['target'],[t for r in prompts.values() for t in r[-64:]])
        matrices[label]=mat
        hashes[label]=digest(f)
    assert hashes['protected']==hashes['p28']
    Path(name+'-hashes.json').write_text(json.dumps(hashes,indent=2))
    with open(name+'.csv','w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['case','step','pos','target','candidate_top','candidate_nll']+[k+'_'+z for k in ('stock','protected','p28') for z in ('top','nll','exact','kl')])
        for i,r in enumerate(matrices['refine']):
            t=r['target']
            q=r['lp'].astype(float)
            vq=np.exp(q)
            assert np.isfinite(q).all() and abs(vq.sum()-1)<1e-4
            row=[list(prompts)[i//64],i%64,r['pos'],t,q.argmax(),-q[t]]
            for control in ('stock','protected','p28'):
                s=matrices[control][i]
                a=s['lp'].astype(float)
                u=np.exp(a)
                assert np.isfinite(a).all() and abs(u.sum()-1)<1e-4
                kl=np.sum(u*(a-q))/u.sum()+np.log(vq.sum()/u.sum())
                row.extend([a.argmax(),-a[t],int(r.tobytes()==s.tobytes()),kl])
            w.writerow(row)
    rows=list(csv.DictReader(open(name+'.csv')))
    print(name,'exact protected',sum(int(x['protected_exact']) for x in rows),'top1',sum(x['candidate_top']==x['protected_top'] for x in rows),'first',next(((x['case'],x['step']) for x in rows if x['protected_exact']=='0'),None),flush=True)
