from pathlib import Path
import subprocess as sp,shlex,difflib,sys
root=Path(__file__).resolve().parent
long=root.parent
port=long.parent/'port'
b=port/'build'
src=port/'src/kernels/cuda'
p=root/'fixed'
p.mkdir(exist_ok=True)
symbol=(root/'fixed.cu').read_text().split('__wrap_')[1].split('(')[0]
f='exl3_pair_w4.cu'
commands=sp.check_output(['ninja','-t','commands','basalt'],cwd=b,text=True).splitlines()
c=port/'src/program/serve/commands.cpp'
cmd=shlex.split(next(l for l in commands if l.endswith(' -c '+str(c))))
text=c.read_text().replace('if (line == "QUIT") return Flow::quit;', 'if (line == "QUIT") { dump_fixed(); return Flow::quit; }')
assert 'dump_fixed()' in text
(p/'commands.cpp').write_text('extern "C" void dump_fixed();\n'+text)
sp.run(cmd[:cmd.index('-MD')]+['-I'+str(c.parent),'-c',str(p/'commands.cpp'),'-o',str(p/'commands.o')],cwd=b,check=True)
a=shlex.split(next(l for l in commands if ' -c '+str(src/f)+' ' in l))
sp.run(a[:a.index('-MD')]+['-I'+str(src),'-Xptxas=-v','-c',str(root/'fixed.cu'),'-o',str(p/'fixed.o')],cwd=b,check=True)
a=shlex.split(commands[-1].split(' && ')[1])
a.insert(1,'-Wl,--wrap='+symbol+',--wrap=main')
(p/'bin').mkdir(exist_ok=True)
a[a.index('-o')+1]=str(p/'bin/basalt')
base=long/'gather120/tile4Limit'
a[a.index('libprefill_stq.a')]=str(base/'kernel.o')
a.insert(a.index('libprefill_i8.a'),str(long/'isolate/dense/i8.o'))
a[a.index('libmodel_qwen4exp_prefill.a')]=str(long/'combine120/tile4Limit/model.a')
i=next(i for i,k in enumerate(a) if k.endswith('.a'))
a[i:i]=map(str,[p/'fixed.o',p/'commands.o',long/'confidence120/slot_window.cpp.o',long/'adapt120/v2/session_request.cpp.o']+[long/'motion/pagehc6144/layout.cpp.o',base/'expert_stq.cpp.o',long/'motion/fastinter/qsa.o'])
sp.run([x for x in a if not x.startswith('--dependency-file=')],cwd=b,check=True)
a[a.index('-o')+1]=str(p/'bin/wide')
a.insert(i,str(root/'wide/w4.o'))
sp.run([x for x in a if not x.startswith('--dependency-file=')],cwd=b,check=True)
