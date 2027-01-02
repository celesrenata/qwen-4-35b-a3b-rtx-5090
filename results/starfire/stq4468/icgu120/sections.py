"""Compare on-disk SM120 ELF text sections independent of symbol name."""
import hashlib,subprocess as sp,tempfile,sys
from pathlib import Path
src=Path(sys.argv[1]).resolve()
def extract(obj):
    with tempfile.TemporaryDirectory() as tmp:
        binary=src/'long/confidence120/bin/basalt' if obj.name=='exl3_pair_w4.cu.o' else obj.parent/'bin/basalt'
        sp.run(['objcopy','--dump-section','.nv_fatbin=module',obj,'copy.o'],cwd=tmp,check=True)
        blob=(Path(tmp)/'module').read_bytes()
        assert binary.read_bytes().count(blob)==1
        sp.check_output(['cuobjdump','-xelf','all',obj],cwd=tmp)
        cubin,=Path(tmp).glob('*.sm_120.cubin')
        raw=cubin.read_bytes()
        out={}
        for line in sp.check_output(['readelf','-SW',cubin],text=True,stderr=sp.DEVNULL).splitlines():
            if '.text.' not in line or 'exl3_pair_bands_v8_dev_kernel' not in line or 'PROGBITS' not in line:continue
            name,kind,addr,offset,size,*_=line.split(']')[1].split()
            if not name.startswith('.text.'):continue
            key='gu' if 'ILi4ELb1E' in name else 'generic'
            assert key not in out
            data=raw[int(offset,16):int(offset,16)+int(size,16)]
            assert len(data)==int(size,16)>1024
            out[key]=hashlib.sha256(data).hexdigest()
            print(obj.name,key,len(data),out[key])
        return out
original=extract(src/'port/build/CMakeFiles/kernels.dir/src/kernels/cuda/exl3_pair_w4.cu.o')
copy=extract(src/'long/icgu120/isolated/isolated.o')
assert copy==original and set(copy)=={'generic'}
assert extract(src/'long/icgu120/fixed/fixed.o')==original
with tempfile.TemporaryDirectory() as td:
    sp.run(['objcopy','--dump-section','.nv_fatbin=module',src/'port/build/CMakeFiles/kernels.dir/src/kernels/cuda/exl3_pair_w4.cu.o','copy.o'],cwd=td,check=True)
    blob=(Path(td)/'module').read_bytes()
    for f in ['confidence120','icgu120/fixed','icgu120/isolated']:
        assert (src/'long'/f/'bin/basalt').read_bytes().count(blob)==1
    print('Original four-warp module present in all three binaries')
