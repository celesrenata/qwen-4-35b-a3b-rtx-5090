from pathlib import Path
import subprocess as sp,shlex,difflib
p=Path(__file__).resolve().parent
long=p.parent
port=long.parent/'port'
b=port/'build'
src=port/'src/program/serve'
f='slot_window.cpp'
prior=long/'adapt120/v2'
orig=(prior/f).read_text()
anchor='    int T = w.T;\n    std::copy(sl.dprob'
assert orig.count(anchor)==1
s=orig.replace('#include "adaptive_verify.hpp"','#include "adaptive_verify.hpp"\n#include "confidence.hpp"')
s=s.replace(anchor,'''    if (!lone_round && sp.greedy && !is_tree && !w.from_sfx && (!sl.guard || !sl.guard->on())
        && w.T > 1 && w.T-1 <= sl.n_dr_neural && adaptive_verify::enabled(s.max_window(), s.max_lookup_window())) {
        w.T = starfire_confidence::rows(starfire_confidence::rule(), sl.dprob, w.T);
    }
'''+anchor)
(p/f).write_text(s)
k='src/program/serve/'+f
h='src/program/serve/confidence.hpp'
diff=''.join(difflib.unified_diff([], (p/'confidence.hpp').read_text().splitlines(True),'/dev/null','b/'+h))
diff+=''.join(difflib.unified_diff(orig.splitlines(True),s.splitlines(True),'a/'+k,'b/'+k))
(p/'confidence.patch').write_text(diff)
commands=sp.check_output(['ninja','-t','commands','basalt'],cwd=b,text=True).splitlines()
a=shlex.split(next(l for l in commands if l.endswith(' -c '+str(src/f))))
sp.run(a[:a.index('-MD')]+['-I'+str(src),'-I'+str(prior),'-c',str(p/f),'-o',str(p/(f+'.o'))],cwd=b,check=True)
a=shlex.split(commands[-1].split(' && ')[1])
(p/'bin').mkdir(exist_ok=True)
a[a.index('-o')+1]=str(p/'bin/basalt')
base=long/'gather120/tile4Limit'
a[a.index('libprefill_stq.a')]=str(base/'kernel.o')
a.insert(a.index('libprefill_i8.a'),str(long/'isolate/dense/i8.o'))
a[a.index('libmodel_qwen4exp_prefill.a')]=str(long/'combine120/tile4Limit/model.a')
i=next(i for i,k in enumerate(a) if k.endswith('.a'))
a[i:i]=map(str,[p/(f+'.o'),long/'adapt120/v2/session_request.cpp.o']+[long/'motion/pagehc6144/layout.cpp.o',base/'expert_stq.cpp.o',long/'motion/fastinter/qsa.o'])
sp.run([x for x in a if not x.startswith('--dependency-file=')],cwd=b,check=True)
