"""Audit recorded QSA watch endpoints, including rank, membership and selection width."""
import re,sys
from pathlib import Path
def trace(name):
    lines=Path(sys.argv[1],f'watch-{name}.log').read_text().splitlines()
    rows=[x for x in lines if 'basalt qsa watch:' in x and 'width ' in x]
    assert len(rows)==950,(name,len(rows))
    for line in rows:
        m=re.search(r'pos (\d+)/(\d+) rank (\d+) tie (\d+) of (\d+) blocks, width (\d+) cells, .* sel (\d+) \((\d+) blocks\)',line)
        assert m,line
        pos,n,rank,ties,blocks,width,selected,count=map(int,m.groups())
        k=512 if 'prefill' in line else 512*int(name[-1])
        keep=min(k,n//4)
        assert n==pos+1 and blocks==n//4 and count==keep and width==4*keep+n%4,line
        assert selected==int(rank+ties<keep),line
    return rows
arms={k+str(m):trace(k+str(m)) for k in ('fp','round','byte') for m in (1,2)}
for a,b in [('fp1','byte1'),('round1','byte1'),('fp2','byte2'),('round2','byte2'),('byte1','byte2')]:
    changes=[(x,y) for x,y in zip(arms[a],arms[b]) if x!=y]
    flips=sum(x.split(' sel ')[1][0]!=y.split(' sel ')[1][0] for x,y in changes)
    print(a,b,'records',len(arms[a]),'different',len(changes),'prefill differences',sum('prefill' in x for x,y in changes),'membership changes',flips)
