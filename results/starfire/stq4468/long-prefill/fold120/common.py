from pathlib import Path
import shlex,subprocess as sp
root=Path(__file__).resolve().parent
long=root.parent
port=long.parent/'port'
b=port/'build'
iso=long/'isolate'
model='src/models/qwen4exp/prefill/'
cu='src/prefill/moe_stq.cu'
expert=model+'expert_stq.cpp'
header='include/basalt/prefill/moe_stq.hpp'
test='tests/kernels/moe_stq_test.cpp'
base=iso/'trimlowband/moe_stq.cu'
def cmds(target):return sp.check_output(['ninja','-t','commands',target],cwd=b,text=True).splitlines()
def run(a):sp.run(a,cwd=b,check=True)
def compile(src,key,dest,target='basalt',includes=()):
    a=next(shlex.split(l) for l in cmds(target) if ' -c ' in l and ('/'+key+' ') in (l+' '))
    a=a[:a.index('-MD')]+['-c',str(src),'-o',str(dest)]
    a[1:1]=['-I'+str(i) for i in includes]
    if key.endswith('.cu'):a+=['-Xptxas=-v']
    run(a)
def link(d,target='basalt',kernel=iso/'trimlowband/kernel.o',extra=(),testobj=None,overlay=None):
    (d/'bin').mkdir(parents=True,exist_ok=True)
    a=shlex.split(cmds(target)[-1].split(' && ')[1])
    a[a.index('-o')+1]=str(d/'bin'/target)
    if 'libprefill_stq.a' in a:a[a.index('libprefill_stq.a')]=str(kernel)
    if target=='basalt':
        a.insert(a.index('libprefill_i8.a'),str(iso/'dense/i8.o'))
        if not overlay:a.insert(a.index('libmodel_qwen4exp_prefill.a'),str(long/'combined4096/layout.o'))
    if overlay:a[a.index('libmodel_qwen4exp_prefill.a')]=str(overlay)
    if testobj:
        a[next(i for i,k in enumerate(a) if k.startswith('CMakeFiles/'+target+'.dir/') and k.endswith('.o'))]=str(testobj)
    i=next(i for i,k in enumerate(a) if k.endswith('.a'))
    a[i:i]=map(str,extra)
    run([x for x in a if not x.startswith('--dependency-file=')])
def write(d,name,data):
    p=d/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(data)
