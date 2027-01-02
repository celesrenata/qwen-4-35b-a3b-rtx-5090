import hashlib,sys,subprocess as sp,re
from pathlib import Path
d,tool=map(Path,sys.argv[1:])
for obj in sorted((d/'src').rglob('*.o')):
    other=d/'fresh'/obj.relative_to(d)
    def code(o):
        if o.name.endswith('.cu.o'):
            sass=sp.check_output([tool,'--dump-sass',o])
            assert len(sass)>50000
            return re.sub(rb'_GLOBAL__N__[0-9a-f]{8}_',b'_GLOBAL__N__UID_',sass)
        return o.read_bytes()
    a,b=code(obj),code(other)
    print(obj.name, a==b,hashlib.sha256(a).hexdigest(),flush=True)
    if a!=b:
        for x,y in zip(a.splitlines(),b.splitlines()):
            if x!=y:print(x[:140],y[:140]);break
