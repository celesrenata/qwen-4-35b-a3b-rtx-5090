"""Offline only. Force x2 verification independently of the key storage mode."""
from pathlib import Path
import subprocess as sp,sys,shlex
root,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
src=root/'src/src/models/qwen4exp/decode/layer.cpp'
b=root/'build31'
cmds=sp.check_output(['ninja','-t','commands','basalt'],cwd=b,text=True).splitlines()
original=src.read_text()
key='g_idx_mult = enabled ? multiplier : 1;'
assert original.count(key)==1
(out/'layer.cpp').write_text(original.replace(key,'g_idx_mult = 2; // diagnostic only'))
cc=shlex.split(next(c for c in cmds if c.endswith(' -c '+str(src))))
sp.run(cc[:cc.index('-MD')]+['-I'+str(src.parent),'-c',str(out/'layer.cpp'),'-o',str(out/'layer.o')],check=True,cwd=b)
for name in ['control','rounded']:
    a=shlex.split(cmds[-1].split(' && ')[1])
    i=a.index('--dependency-file=CMakeFiles/basalt.dir/link.d')
    assert a[i-1]=='-Xlinker'
    del a[i-1:i+1]
    a[a.index('-o')+1]=str(out/name/'wide')
    start=next(i for i,v in enumerate(a) if v.endswith('.a'))
    a[start:start]=map(str,[out/'layer.o',out/name/'native_qsa_indexer.o',out/name/'qsa_dec_fused.o'])
    sp.run(a,cwd=b,check=True)
