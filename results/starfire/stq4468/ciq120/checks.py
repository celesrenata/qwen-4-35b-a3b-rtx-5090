from pathlib import Path
import json,re,sys
from collections import Counter
root=Path(sys.argv[1])
for arm,k in [('fp32',2048),('x1',2048),('x2',4096)]:
    text=(root/f'watch-{arm}.log').read_text()
    counts=Counter()
    for line in text.splitlines():
        if 'basalt qsa watch:' not in line or 'width ' not in line:continue
        match=re.search(r'pos (\d+)/(\d+).*width (\d+) cells',line)
        assert match,line
        pos,n,width=map(int,match.groups())
        prompt='prefill' in line
        cap=2048 if prompt else k
        expect=4*min(n//4,cap//4)+n%4
        assert width==expect,(line,expect)
        counts['prefill' if prompt else 'decode']+=1
    print(arm,counts)
    assert counts['decode']>0
for name in ['watch-x1','watch-x2']:
    records=json.loads(Path(name+'.json').read_text())
    for i in range(0,len(records),64):
        block=records[i:i+64]
        print(name,block[0][0], 'first changed row',next((r[0] for r in block if not r[6]),None))
