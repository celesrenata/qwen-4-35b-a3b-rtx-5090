"""Keep replayable sets and paired per-position statistics without storing full logits in git."""
import json,csv,lzma,sys
import numpy as np
from pathlib import Path
from analyze import matrix, records, prompts
def collect(arm):
    family=arm.split('-')[0]
    ref=family+'-base'
    r=records(arm)
    packed=[]
    for case in r:
        blocks=case['blocks']
        for p in [4095,8191,12287,*range(16368,16383+int(case['case'].startswith('score')))]:
            for l in range(10):
                ids=blocks.pop(f'{l}:{p}')
                assert len(ids)==len(set(ids))==512 and ids==sorted(ids) and 0<=min(ids)<=max(ids)<(p+1)//4
                packed.append(ids)
        assert not blocks
    a=np.zeros((len(packed),4096),dtype='u1')
    np.put_along_axis(a,np.array(packed),1,axis=1)
    bits=np.packbits(a,axis=1,bitorder='little').tobytes()
    file=Path('sets')/(arm+'.xz')
    base=Path('sets')/(ref+'.xz')
    if arm!=ref and bits==lzma.decompress(base.read_bytes()):
        file.with_suffix('.same').write_text(ref+'\n')
    else:file.write_bytes(lzma.compress(bits,preset=3))
    score(arm)
def score(arm):
    ref=arm.split('-')[0]+'-base'
    with open('rows/'+arm+'.csv','w') as out:
        w=csv.writer(out)
        w.writerow('fixture pos target exact ref_top candidate_top ref_nll candidate_nll kl'.split())
        for i,(x,y) in enumerate(zip(matrix(ref),matrix(arm))):
            p,q=[v['lp'].astype(float) for v in [x,y]]
            u,v=np.exp(p),np.exp(q)
            t=x['target']
            kl=np.sum(u*(p-q))/u.sum()+np.log(v.sum()/u.sum())
            w.writerow([list(prompts)[i//64],x['pos'],t,int(x.tobytes()==y.tobytes()),p.argmax(),q.argmax(),-p[t],-q[t],kl])
    print(arm,flush=True)
if __name__=='__main__':
    for name in sys.argv[2:]:collect(name)
