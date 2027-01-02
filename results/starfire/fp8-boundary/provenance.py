"""Compare the original five windows against the previous campaign without relying on filenames alone."""
import hashlib,sys
from pathlib import Path
root=Path(sys.argv[1])
old=Path('../stq4468/ciq120/scores.sha256')
previous={Path(f).name:h for h,f in (row.split() for row in old.read_text().splitlines())}
for name,oldname in [('fp1','fp32'),('byte1','x1'),('byte2','x2')]:
    for prefix,n in [('',320),('watch-',256)]:
        h=hashlib.sha256()
        with (root/(prefix+name+'.bin')).open('rb') as f:
            for _ in range(n):
                data=f.read(12+4*248320)
                assert len(data)==12+4*248320
                h.update(data)
        print(prefix+name,h.hexdigest(),h.hexdigest()==previous[prefix+oldname+'.bin'])
