from pathlib import Path
import subprocess as sp,shlex,difflib
p=Path(__file__).resolve().parent
long=p.parent
port=long.parent/'port'
b=port/'build'
src=port/'src/program/serve'
f='session_request_read.cpp'
orig=(src/f).read_text()
anchor='    const int64_t fold_max = std::min<int64_t>(kWindowReadMax, rt_.session().prompt_fold_read_limit());'
assert orig.count(anchor)==1
s=orig.replace('#include <array>','#include <array>\n#include <cstdlib>\n#include <string_view>')
s=s.replace(anchor,'''    // Opt in to interleaving medium text reads with existing decode windows.
    // Leave initial fills, checkpoints, constrained and solo requests unchanged.
    static const int pace_rows = [] {
        const char* arg = std::getenv("STARFIRE_PACE_ROWS");
        if (arg && std::string_view(arg) == "192") return 192;
        if (arg && std::string_view(arg) == "512") return 512;
        return 0;
    }();
    int64_t fold_limit = kWindowReadMax;
    if (pace_rows && batch && runtime_.admit_slot >= 0 && fw > 1 && req_sp.greedy &&
        !req_decode_only && ppl == nullptr && !(gguard && gguard->on()) &&
        at == 0 && to == n - 1 && blocks_.empty() && n - 1 > fold_limit && n - 1 <= pace_rows) {
        for (const BSlot& other : rt_.bs) {
            if (other.active && other.pend.empty() && other.produced > 0) {
                fold_limit = pace_rows;
                break;
            }
        }
    }
    const int64_t fold_max = std::min<int64_t>(fold_limit, rt_.session().prompt_fold_read_limit());''')
s=s.replace('            defer_read = at;', '''            if (fold_max > kWindowReadMax && n - 1 - at > kWindowReadMax)
                std::fprintf(stderr, "STARFIRE paced %d %lld\\n", runtime_.admit_slot, (long long) (n - 1 - at));
            defer_read = at;''')
assert s.count('STARFIRE paced')==1
(p/f).write_text(s)
k='src/program/serve/'+f
(p/'pace.patch').write_text(''.join(difflib.unified_diff(orig.splitlines(True),s.splitlines(True),'a/'+k,'b/'+k)))
sp.run(['git','apply','--check',str(p/'pace.patch')],cwd=port,check=True)
commands=sp.check_output(['ninja','-t','commands','basalt'],cwd=b,text=True).splitlines()
a=shlex.split(next(l for l in commands if l.endswith(' -c '+str(src/f))))
sp.run(a[:a.index('-MD')]+['-I'+str(src),'-c',str(p/f),'-o',str(p/(f+'.o'))],cwd=b,check=True)
a=shlex.split(commands[-1].split(' && ')[1])
(p/'bin').mkdir(exist_ok=True)
a[a.index('-o')+1]=str(p/'bin/basalt')
base=long/'gather120/tile4Limit'
a[a.index('libprefill_stq.a')]=str(base/'kernel.o')
a.insert(a.index('libprefill_i8.a'),str(long/'isolate/dense/i8.o'))
a[a.index('libmodel_qwen4exp_prefill.a')]=str(long/'combine120/tile4Limit/model.a')
i=next(i for i,k in enumerate(a) if k.endswith('.a'))
a[i:i]=map(str,[p/(f+'.o'),long/'adapt120/v2/session_request.cpp.o',long/'adapt120/v2/slot_window.cpp.o']+[long/'motion/pagehc6144/layout.cpp.o',base/'expert_stq.cpp.o',long/'motion/fastinter/qsa.o'])
sp.run([x for x in a if not x.startswith('--dependency-file=')],cwd=b,check=True)
