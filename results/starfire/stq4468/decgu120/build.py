from pathlib import Path
import subprocess as sp,shlex,difflib,sys
root=Path(__file__).resolve().parent
long=root.parent
port=long.parent/'port'
b=port/'build'
src=port/'src/kernels/cuda'
name=sys.argv[1]
assert name in ('shape','static64')
p=root/name
p.mkdir(exist_ok=True)
patch=''
for f in ['exl3_band_pair.cuh','exl3_pair_launch.cuh','exl3_pair_w4.cu']:
    orig=s=(src/f).read_text()
    if f=='exl3_band_pair.cuh':
        i=s.index('// Device-planned band-pair')
        t=s[i:].replace('template<int NWARP>', 'template<int NWARP, bool GU = false>').replace('dev_stage<NWARP>','dev_stage<NWARP, GU>')
        t=t.replace('a.n_in','nin').replace('a.n_out','nout').replace('a.is_down','down')
        t=t.replace('    const int warp =','''    const int nin = GU ? 2048 : a.n_in, nout = GU ? 512 : a.n_out;
    const bool down = !GU && a.is_down;
    const int warp =''')
        if name=='static64':
            t=t.replace('if (window == cpu::kStqPairW18Window)', '''if (GU && n == 64 && window == 16 && nc > 4) {
                band_pair_cpasync_wide_impl<64, 2, 256, false, 16>(
                    tiles, 64, 0u, 0u, 0u, b0, b1, xm, e, nc, nin,
                    part[0][warp], part[1][warp], nullptr, wsmem[warp], lane, false);
            } else if (window == cpu::kStqPairW18Window)''')
        s=s[:i]+t
    if f=='exl3_pair_launch.cuh':
        s=s.replace('#pragma once','#pragma once\n#include <cstdio>').replace('    launch_pdl(bands ?', '''    if constexpr (NWARP == 4) {
        if (bands && !a.is_down && a.n_mat == 2 && a.n_in == 2048 && a.n_out == 512) {
            static const int logged = std::fprintf(stderr, "STARFIRE GU '''+name+''' gridX=%u\\n", grid.x);
            (void) logged;
            launch_pdl(exl3_pair_bands_v8_dev_kernel<4, true>, grid, dim3(128), 0, s, a);
            return;
        }
    }
    launch_pdl(bands ?''')
    (p/f).write_text(s)
    k=str((src/f).relative_to(port))
    patch+=''.join(difflib.unified_diff(orig.splitlines(True),s.splitlines(True),'a/'+k,'b/'+k))
file=root/(name+'.patch')
file.write_text(patch)
sp.run(['git','apply','--check',str(file)],cwd=port,check=True)
commands=sp.check_output(['ninja','-t','commands','basalt'],cwd=b,text=True).splitlines()
a=shlex.split(next(l for l in commands if ' -c '+str(src/f)+' ' in l))
sp.run(a[:a.index('-MD')]+['-I'+str(src),'-Xptxas=-v','-c',str(p/f),'-o',str(p/'w4.o')],cwd=b,check=True)
a=shlex.split(commands[-1].split(' && ')[1])
(p/'bin').mkdir(exist_ok=True)
a[a.index('-o')+1]=str(p/'bin/basalt')
base=long/'gather120/tile4Limit'
a[a.index('libprefill_stq.a')]=str(base/'kernel.o')
a.insert(a.index('libprefill_i8.a'),str(long/'isolate/dense/i8.o'))
a[a.index('libmodel_qwen4exp_prefill.a')]=str(long/'combine120/tile4Limit/model.a')
i=next(i for i,k in enumerate(a) if k.endswith('.a'))
a[i:i]=map(str,[p/'w4.o',long/'confidence120/slot_window.cpp.o',long/'adapt120/v2/session_request.cpp.o']+[long/'motion/pagehc6144/layout.cpp.o',base/'expert_stq.cpp.o',long/'motion/fastinter/qsa.o'])
sp.run([x for x in a if not x.startswith('--dependency-file=')],cwd=b,check=True)
