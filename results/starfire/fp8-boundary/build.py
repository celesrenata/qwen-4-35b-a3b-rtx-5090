"""Build two isolated FP32-reader controls from overnight31. No GPU access."""
import difflib, hashlib, os, re, shlex, subprocess as sp, sys
from pathlib import Path
os.environ['CUDA_VISIBLE_DEVICES']=''
root, out = [Path(x).resolve() for x in sys.argv[1:]]
b=root/'build31'
src=root/'src/src/models/qwen4exp/kernels'
commands=sp.check_output(['ninja','-t','commands','basalt'],cwd=b,text=True).splitlines()
link=shlex.split(commands[-1].split(' && ')[1])
i=link.index('--dependency-file=CMakeFiles/basalt.dir/link.d')
assert link[i-1]=='-Xlinker'
del link[i-1:i+1]
for arm in ('control','rounded'):
    d=out/arm
    d.mkdir()
    objects=[]
    patches=[]
    for stem,expected in [('native_qsa_indexer',5),('qsa_dec_fused',4)]:
        cu=stem+'.cu'
        inc=stem+'_body.inc'
        (d/cu).write_bytes((src/cu).read_bytes())
        text=(src/inc).read_text()
        # Only the physical pool is round-tripped. The dead and tail buffers stay FP32.
        repl,n=re.subn(r'\b(pooled\[[^;]+?\] = )(y|dd|dead\[d\]);',
                      r'\1kv4_e4m3_value(kv4_e4m3_code(\2));',text)
        if n!=expected:raise ValueError((stem,n))
        (d/inc).write_text(repl if arm=='rounded' else text)
        path='src/models/qwen4exp/kernels/'+inc
        patches.extend(difflib.unified_diff(text.splitlines(True),repl.splitlines(True),'a/'+path,'b/'+path))
        cmd=shlex.split(next(c for c in commands if ' -c '+str(src/cu)+' ' in c))
        obj=str(d/(stem+'.o'))
        sp.run(cmd[:cmd.index('-MD')]+['-I'+str(src),'-c',str(d/cu),'-o',obj],cwd=b,check=True)
        objects.append(obj)
    if arm=='rounded':(out/'diagnostic.patch').write_text(''.join(patches))
    cmd=link.copy()
    cmd[cmd.index('-o')+1]=str(d/'basalt')
    start=next(i for i,v in enumerate(cmd) if v.endswith('.a'))
    cmd[start:start]=objects
    sp.run(cmd,cwd=b,check=True)
    print(arm,hashlib.file_digest((d/'basalt').open('rb'),'sha256').hexdigest(),flush=True)
