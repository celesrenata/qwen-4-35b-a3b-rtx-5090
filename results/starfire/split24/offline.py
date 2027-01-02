"""Host-only arithmetic check of the CUDA writer source and a constructed rank reversal."""
from pathlib import Path
import sys,struct,subprocess,tempfile
sys.path.insert(0,str(Path('../../../tools/starfire').resolve()))
from indexer_precision_review import split24,p28_roundtrip,bf16
import numpy as np
src=Path('split24.cuh').read_text()
src=src[src.index('__device__'):].replace('__device__ __forceinline__','inline')
header="""#include <bit>
#include <cstdio>
unsigned __float_as_uint(float f) {return std::bit_cast<unsigned>(f);}
float __uint_as_float(unsigned u) {return std::bit_cast<float>(u);}
"""
main="""int main(){unsigned u;while(fread(&u,4,1,stdin)) {
unsigned v=__float_as_uint(split24_sim(__uint_as_float(u)));fwrite(&v,4,1,stdout);}}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe=Path(tmp)/'check'
    subprocess.run(['g++','-O3','-std=c++20','-x','c++','-','-o',exe],input=(header+src+main).encode(),check=True)
    def simulate(u):
        return np.frombuffer(subprocess.check_output([exe],input=u.astype('<u4').tobytes()),dtype='<u4')
    grid=np.arange(65536,dtype=np.int64)
    count=0
    for lo in [0,1,127]:
        for sign in [0,1]:
            for e in [0,103,104,118,119,127,133,134,254]:
                u=grid+((sign<<31)|(e<<23)|(lo<<16))
                result=simulate(u)
                expected=np.array([(h<<16)+258*q for h,q in map(split24,u.tolist())])
                assert np.array_equal(expected,result)
                count+=len(u)
    print(count,'finite encodings in host-compiled writer matched CPU reference')
    special=np.array([0x7f800000,0xff800000,0x7fc00001,0xffc12345,0x7fffffff,0xffffffff],dtype='<u4')
    assert np.array_equal(simulate(special),special)
    print('Nonfinite payloads preserved on host. Finite maxima reconstruct as',*[hex(x) for x in simulate(np.array([0x7f7fffff,0xff7fffff]))])
    # One active head reads dimensions 0 and 1 with unit weights. All other
    # products are zero. Thus reduction order and FMA contraction cannot change
    # these two positive scores. This models ordinary prompt keys read in decode.
    keys=np.zeros((4096,2),dtype='<f4')
    keys[:511,0]=2.
    keys[511]=[1+128*2**-23,0]
    keys[512]=[1.,2**-23]
    a=keys.view('<u4')
    p28=np.array(list(map(p28_roundtrip,a.flatten().tolist())),dtype='<u4').reshape(a.shape)
    residual=simulate(a).reshape(a.shape)
    assert np.array_equal(bf16(a),bf16(residual))
    def select(v):
        scores=np.sum(v.view('<f4'),axis=1,dtype='<f4')
        pick=np.argsort(-scores,kind='stable')[:512]
        return scores[511:513].tolist(),int(pick[-1])
    for name,v in [('protected',a),('packed28',p28),('split24',residual)]:
        score,block=select(v)
        print('Synthetic 4096-block cutoff',name,score,'last selected block',block)
        assert block==(512 if name=='split24' else 511)
