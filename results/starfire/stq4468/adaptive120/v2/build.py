from pathlib import Path
import subprocess as sp,shlex,difflib,concurrent.futures
p=Path(__file__).resolve().parent
long=p.parent.parent
port=long.parent/'port'
b=port/'build'
src=port/'src/program/serve'
def change(s,a,z):
    assert s.count(a)==1,a
    return s.replace(a,z)
def generate(file):
    orig=(src/file).read_text()
    s=change(orig,'#include "err_line.hpp"', '#include "err_line.hpp"\n#include "adaptive_verify.hpp"')
    if file=='session_request.cpp':
        s=change(s,', widest = max_lookup_window();',';')
        s=change(s,'    // sampled or constrained:', '''    const bool adaptive = req_sp.greedy && !constrained && adaptive_verify::enabled(max_window(), max_lookup_window());
    const int widest = adaptive ? adaptive_verify::limit(wide_copy_) : max_lookup_window();
    // sampled or constrained:''')
        key='        wide_copy_.observe(max_window(), max_lookup_window(), from_sfx, sfx_match, T, a);'
        s=change(s,key,key+'''
    else if (adaptive_verify::enabled(max_window(), max_lookup_window()))
        adaptive_verify::observe(wide_copy_, from_sfx, T, a);''')
    else:
        s=change(s,'        const int widest = s.max_lookup_window();','''        const bool adaptive = greedy && !constrained && adaptive_verify::enabled(s.max_window(), s.max_lookup_window());
        const int widest = adaptive ? adaptive_verify::limit(sl.wide_copy) : s.max_lookup_window();''')
        s=change(s,'const int extra = lone_round && greedy && !constrained','const int extra = !adaptive && lone_round && greedy && !constrained')
        key='            sl.wide_copy.observe(s.max_window(), s.max_lookup_window(), w.from_sfx, w.match, T, a);'
        s=change(s,key,key+'''
        else if (adaptive_verify::enabled(s.max_window(), s.max_lookup_window()))
            adaptive_verify::observe(sl.wide_copy, w.from_sfx, T, a);''')
        key='            std::fprintf(f, "W %d %d %d'
        s=change(s,key,'''            if (adaptive_verify::enabled(s.max_window(), s.max_lookup_window()))
                std::fprintf(f, "A %d %d %d\\n", b, adaptive_verify::limit(sl.wide_copy), fin != nullptr);
'''+key)
    (p/file).write_text(s)
    return diff(file,orig,s)
def diff(f,a,z):
    k='src/program/serve/'+f
    return ''.join(difflib.unified_diff(a.splitlines(True),z.splitlines(True),'a/'+k if a else '/dev/null','b/'+k))
files=['session_request.cpp','slot_window.cpp']
(p/'adaptive.patch').write_text(diff('adaptive_verify.hpp','',(p/'adaptive_verify.hpp').read_text())+''.join(map(generate,files)))
sp.run(['git','apply','--check',str(p/'adaptive.patch')],cwd=port,check=True)
commands=sp.check_output(['ninja','-t','commands','basalt'],cwd=b,text=True).splitlines()
def compile_file(f):
    a=shlex.split(next(l for l in commands if l.endswith(' -c '+str(src/f))))
    sp.run(a[:a.index('-MD')]+['-I'+str(src),'-c',str(p/f),'-o',str(p/(f+'.o'))],cwd=b,check=True)
with concurrent.futures.ThreadPoolExecutor(2) as pool:list(pool.map(compile_file,files))
a=shlex.split(commands[-1].split(' && ')[1])
(p/'bin').mkdir(exist_ok=True)
a[a.index('-o')+1]=str(p/'bin/basalt')
base=long/'gather120/tile4Limit'
a[a.index('libprefill_stq.a')]=str(base/'kernel.o')
a.insert(a.index('libprefill_i8.a'),str(long/'isolate/dense/i8.o'))
a[a.index('libmodel_qwen4exp_prefill.a')]=str(long/'combine120/tile4Limit/model.a')
i=next(i for i,k in enumerate(a) if k.endswith('.a'))
a[i:i]=map(str,[p/(f+'.o') for f in files]+[long/'motion/pagehc6144/layout.cpp.o',base/'expert_stq.cpp.o',long/'motion/fastinter/qsa.o'])
sp.run([x for x in a if not x.startswith('--dependency-file=')],cwd=b,check=True)
