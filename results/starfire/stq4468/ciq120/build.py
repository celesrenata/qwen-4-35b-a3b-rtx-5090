from pathlib import Path
import subprocess as sp, shlex
root=Path(__file__).resolve().parent
long=root.parent
port=long.parent/'port'
b=port/'build'
src=port/'src/kernels/cuda'
p=long/'shared120'
commands=sp.check_output(['ninja','-t','commands','basalt'],cwd=b,text=True).splitlines()
f='exl3_pair_w4.cu'
a=shlex.split(next(l for l in commands if ' -c '+str(src/f)+' ' in l))
sp.run(a[:a.index('-MD')]+['-I'+str(src),'-Xptxas=-v','-Xptxas=--apply-controls='+str(root/'test.acf'),'-c',str(p/'wide'/f),'-o',str(root/'w4.o')],cwd=b,check=True)
a=shlex.split(commands[-1].split(' && ')[1])
(root/'bin').mkdir(exist_ok=True)
a[a.index('-o')+1]=str(root/'bin/basalt')
base=long/'gather120/tile4Limit'
a[a.index('libprefill_stq.a')]=str(base/'kernel.o')
a.insert(a.index('libprefill_i8.a'),str(long/'isolate/dense/i8.o'))
a[a.index('libmodel_qwen4exp_prefill.a')]=str(long/'combine120/tile4Limit/model.a')
i=next(i for i,k in enumerate(a) if k.endswith('.a'))
a[i:i]=map(str,[root/'w4.o',long/'confidence120/slot_window.cpp.o',long/'adapt120/v2/session_request.cpp.o']+[long/'motion/pagehc6144/layout.cpp.o',base/'expert_stq.cpp.o',long/'motion/fastinter/qsa.o'])
sp.run([x for x in a if not x.startswith('--dependency-file=')],cwd=b,check=True)
symbol=(p/'fixed.cu').read_text().split('__wrap_')[1].split('(')[0]
a.insert(1,'-Wl,--wrap='+symbol+',--wrap=main')
a[a.index('-o')+1]=str(root/'bin/fixed')
i=a.index(str(root/'w4.o'))+1
a[i:i]=map(str,[p/'fixed/fixed.o',p/'fixed/commands.o'])
sp.run([x for x in a if not x.startswith('--dependency-file=')],cwd=b,check=True)
