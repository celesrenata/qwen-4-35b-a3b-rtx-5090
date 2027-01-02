from pathlib import Path
import subprocess as sp,shlex,difflib
p=Path(__file__).resolve().parent
long=p.parent.parent
port=long.parent/'port'
b=port/'build'
src=port/'src/program/serve'
f='batch_round.cpp'
orig=(src/f).read_text()
s=orig
def change(a,z):
    global s
    assert s.count(a)==1,(a,s.count(a))
    s=s.replace(a,z)
change('#include "slot_window.hpp"', '''#include "slot_window.hpp"
#include <cstdlib>
#include <cstdio>
extern "C" uint64_t sf_mark(int);
''')
anchor='        const Clock::time_point tw0 = Clock::now();\n        Clock::time_point tw1;'
change(anchor,'''        static int serial = 0;
        static FILE* logsf = std::fopen(std::getenv("SF_GROUPS"),"w");
        static const bool oracle = std::getenv("SF_TRIM") != nullptr;
        const bool timed = bs[(size_t)act[group.front()]].max_new == 256;
        const int gid = timed ? ++serial : 0;
        std::vector<int> origrows, reqids, produced0;
        if (timed) {
            for (const size_t i : group) {
                auto& w = wins[i];
                const int b = act[i];
                const auto& slot=bs[(size_t)b];
                int32_t ref[257];
                FILE* fp = std::fopen((std::string(std::getenv("SF_REF"))+"/"+std::to_string(b)).c_str(),"rb");
                if (!fp || std::fread(ref,sizeof(int32_t),257,fp)!=257) std::abort();
                std::fclose(fp);
                origrows.push_back(w.T);
                reqids.push_back(ref[0]);
                produced0.push_back((int)slot.produced);
                if (oracle && !w.reading && w.T > 1) {
                    int keep=1;
                    while(keep<w.T && slot.produced+keep<256 && w.win[keep]==ref[slot.produced+keep]) ++keep;
                    if (keep<w.T) {
                        w.T=w.d.n_tokens=keep;
                        if (keep==1) {
                            w.d.next_token=w.out.data();
                            w.d.row_tokens=nullptr;
                            w.d.tree_accepted=nullptr;
                            w.d.drawn_drafts=false;
                        }
                    }
                }
            }
        }
        const uint64_t begin_sf = timed ? sf_mark(10*gid+1) : 0;
'''+anchor)
change('        bool group_busy = false;', '''        const uint64_t end_sf = timed ? sf_mark(10*gid+2) : 0;
        bool group_busy = false;''')
anchor='        const Clock::time_point kept0 = Clock::now();'
change(anchor,'''        const uint64_t keep_sf = timed ? sf_mark(10*gid+3) : 0;
'''+anchor)
anchor='        for (const size_t i : group) slot_window_emit(act[i], wins[i]);'
change(anchor,'''        const uint64_t draft_sf = timed ? sf_mark(10*gid+4) : 0;
'''+anchor)
anchor='        basalt::model::beside_yield().store(false, std::memory_order_release);\n    }\n    // (a round'
change(anchor,'''        if(timed) {
            const auto stop_sf=sf_mark(0);
            std::fprintf(logsf,"G %d %d %zu %llu %llu %llu %llu %llu\\n",gid,n_act,ds.size(),
                         (unsigned long long)begin_sf,(unsigned long long)end_sf,(unsigned long long)keep_sf,
                         (unsigned long long)draft_sf,(unsigned long long)stop_sf);
            int j=0;
            for(const size_t i:group) {
                const auto& w=wins[i];
                std::fprintf(logsf,"W %d %d %d %d %d %d %d %d %d %d %d\\n",gid,act[i],reqids[j],produced0[j],
                  (int)w.reading,(int)w.from_sfx,origrows[j],w.T,w.a,w.kept,w.want);
                ++j;
            }
        }
'''+anchor)
(p/f).write_text(s)
k='src/program/serve/'+f
(p/'profile.patch').write_text(''.join(difflib.unified_diff(orig.splitlines(True),s.splitlines(True),'a/'+k,'b/'+k)))
sp.run(['git','apply','--check',str(p/'profile.patch')],cwd=port,check=True)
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
a.insert(a.index('-o'),str(p/'profile.so'))
sp.run([x for x in a if not x.startswith('--dependency-file=')],cwd=b,check=True)
