"""Experimental one-window protocol for a fresh GEN 1, a private socket and greedy target."""
from pathlib import Path
p=Path('/tmp/sf25-celes/engine/src/models/qwen4exp')
base=Path('../S0.14/base/src/models/qwen4exp')
def patch(f,a,b):
 s=(base/f).read_text()
 assert s.count(a)==1
 (p/f).write_text('#include <cstdlib>\n#include <unistd.h>\n#include <cstdio>\n'+s.replace(a,b))
patch('cli/options.cpp','o.spec = 1;   // one-token','o.spec = std::getenv("SF25_SOCKET") ? 8 : 1;   // one-token')
patch('serve/qfn_solo.cpp','const bool ran = ver.run(r.n_tokens, r.tokens, r.pos, win_pool_fn, win_pool_user, solo_out, e);','''const char *fd = std::getenv("SF25_SOCKET");
    int32_t input[8]={r.tokens[0]};
    FILE* chan=nullptr;
    if (fd) {
        if (!sp.greedy || r.n_tokens!=1 || r.pos<3 || r.pos>=2048 || hn || ver.max_t()<8)
            return {Status::Error,"expected a single greedy anchor with 8-row capacity"};
        static FILE* stream=fdopen(dup(std::atoi(fd)),"w");
        static FILE* reader=fdopen(std::atoi(fd),"r");
        chan=stream;
        if (!chan || !reader) std::abort();
        std::fprintf(chan,"%lld %d\\n",(long long)r.pos,input[0]);
        std::fflush(chan);
        for(int j=1;j<8;++j)
            if(std::fscanf(reader,"%d",&input[j])!=1 || input[j]<0 || input[j]>=n_vocab) std::abort();
    }
    const bool ran = ver.run(fd?8:r.n_tokens, fd?input:r.tokens, r.pos, win_pool_fn, win_pool_user, solo_out, e);
    if (chan && ran) {
        for(int j=0;j<8;++j) std::fprintf(chan,"%d%c",solo_out[j],j==7?'\\n':' ');
        std::fflush(chan);
    }''')
