#include "adaptive_verify.hpp"
#include <cassert>
#include <cstdio>
namespace policy=basalt::program::serve::adaptive_verify;
int main(int argc,char**) {
    assert(policy::enabled(8,16)==(argc>1));
    assert(!policy::enabled(4,16) && !policy::enabled(8,12));
    basalt::spec::WideCopy state,other;
    assert(policy::limit(state)==8);
    for(int rows=1;rows<=16;rows++)
        for(int accepted=0;accepted<rows;accepted++)
            for(bool copy:{true,false}){
                policy::observe(state,copy,rows,accepted);
                const bool wide=(copy && rows>=8 && (double)accepted/(rows-1)>=0.85) || (rows==8 && accepted==7);
                assert(policy::limit(state)==(wide?16:8));
                assert(policy::limit(other)==8);
            }
    policy::observe(state,true,8,6);
    other=state;
    policy::observe(state,true,16,12);
    assert(policy::limit(state)==8 && policy::limit(other)==16);
    policy::observe(other,false,8,6);
    assert(policy::limit(other)==8);
    puts("acceptance boundaries and request isolation PASS");
}
