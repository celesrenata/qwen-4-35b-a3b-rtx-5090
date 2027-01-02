import hashlib,sys,subprocess as sp,tempfile
from pathlib import Path
src=Path(sys.argv[1]).resolve()
obj=src/'port/build/CMakeFiles/kernels.dir/src/kernels/cuda/exl3_pair_w4.cu.o'
with tempfile.TemporaryDirectory() as tmp:
    tmp=Path(tmp)
    sp.run(['objcopy','--dump-section','.nv_fatbin='+str(tmp/'blob'),obj,tmp/'copy.o'],check=True)
    blob=(tmp/'blob').read_bytes()
    assert len(blob)>1000000
    print('w4 fatbin',len(blob),hashlib.sha256(blob).hexdigest())
    for name in ['confidence120','isogu120/isolated']:
        f=src/'long'/name/'bin/basalt'
        data=f.read_bytes()
        assert data.count(blob)==1
        print(name,hashlib.sha256(data).hexdigest(),'match offset',data.index(blob))
