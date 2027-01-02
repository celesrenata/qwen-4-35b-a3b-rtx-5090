"""Build single-decision counterfactuals from first mismatches at identical queries."""
from pathlib import Path
import numpy as np,sys
sys.path.insert(0,'..')
s=Path('../trace.cu').read_text()
dt=np.dtype([(x,'<i4') for x in 'pos layer token n row width blocks cells'.split()]+[('ids','<i4',2052),('q','<f4',512)])
code=[]
for i in map(int,sys.argv[2:]):
    n=131072 if i in (2,4,5) else 258048
    a,b=[np.load(f'../evidence/{arm}-{i}.npz') for arm in ('protected','refine')]
    diffs=np.flatnonzero(np.any(a['sets'][:len(b['sets'])]!=b['sets'],axis=1))
    if not len(diffs):continue
    j=int(diffs[0])
    step,l=divmod(j,10)
    pos=n-1+step
    layer=3+4*l
    assert a['query'][j]==b['query'][j]
    def raw(arm):
        x=np.memmap(Path(sys.argv[1])/'bench'/arm/f'{i}.bin',mode='r',dtype=dt)
        return x[(x['pos']==pos)&(x['layer']==layer)][-1]
    x,y=raw('protected'),raw('refine')
    assert np.array_equal(x['q'].view('u4'),y['q'].view('u4'))
    w=int(x['width'])
    assert w==y['width'] and x['token']==y['token']
    print(i,pos,layer,step,w)
    for field,v in [('before',y['ids'][:w]),('after',x['ids'][:w]),('query',x['q'].view('i4'))]:
        code.append(f'__device__ const int {field}{i}[]={{'+','.join(map(str,v))+'};')
    tag='        if(t==0){'
    inject=f"""
        if (s[0]=={pos} && layer=={layer} && tokens && tokens[i]=={x['token']} && count=={w} && cap>=count) {{
            if(t==0) {{
                int *dest=const_cast<int*>(ids)+i*cap;
                bool match=true;
                for(int k=0;k<512;k++)match &= __float_as_int(q[i*512+k])==query{i}[k];
                for(int k=0;k<count;k++)match &= dest[k]==before{i}[k];
                if(match)for(int k=0;k<count;k++)dest[k]=after{i}[k];
            }}
            __syncthreads();
        }}
"""
    s=s.replace(tag,inject+tag)
Path('trace.cu').write_text(s.replace('namespace {','namespace {\n'+'\n'.join(code)))
