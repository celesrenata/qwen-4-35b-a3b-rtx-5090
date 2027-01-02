from common import *
import sys,re
motion=long/'motion'
hc=motion/'pagehc6144'
prior=long/'launch'/'mixtailpackwidemax'
base=long/'pair120'/'pairsmall'
def make(name):
    from variants import change
    d=root/name
    s=change((base/cu).read_text(),name)
    assert s!=(base/cu).read_text()
    write(d,cu,s)
    compile(d/cu,cu,d/'kernel.o',includes=[hc/'include'])
    link(d,'moe_stq_test',d/'kernel.o',testobj=long/'proj/reference/test.o')
    obj=prior/'expert_stq.cpp.o'
    if (d/expert).exists():
        obj=d/'expert_stq.cpp.o'
        compile(d/expert,expert,obj,includes=[hc/'include',port/model])
    alt=long/"combine120/tile4Limit"
    key=model+"kernels_body_hc.inc"
    write(d,key,(alt/key).read_text())
    overlay=alt/"model.a"
    link(d,kernel=d/'kernel.o',extra=[hc/'layout.cpp.o',obj,motion/'fastinter/qsa.o'],overlay=overlay)
if __name__=='__main__':make(sys.argv[1])
