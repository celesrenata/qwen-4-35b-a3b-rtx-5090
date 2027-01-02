"""Fail closed on storage mismatches and on changes before the first eviction."""
import csv,hashlib,sys
from pathlib import Path
root=Path(sys.argv[1]) if len(sys.argv)>1 else None
for prefix,n in [('',1664),('watch-',256)]:
    hashes={f:h for h,f in (x.split() for x in Path(prefix+'scores.sha256').read_text().splitlines())}
    assert len(hashes)==6
    if root:
        for f,h in hashes.items():
            with (root/f).open('rb') as stream: assert hashlib.file_digest(stream,'sha256').hexdigest()==h
    rows=list(csv.DictReader(open(prefix+'rows.csv')))
    assert len(rows)==6*n
    for k in ('1','2'):
        a,b='round'+k,'byte'+k
        assert hashes[prefix+a+'.bin']==hashes[prefix+b+'.bin'],(a,b)
        pair=[x for x in rows if x['reference']==a and x['candidate']==b]
        assert len(pair)==n and all(x['exact']=='1' and float(x['kl'])==0 for x in pair)
    early=[x for x in rows if int(x['pos'])<2051]
    assert early and all(x['exact']=='1' for x in early)
    print(prefix or 'standard',n,'rows per arm, both storage comparisons exact, no drift through position 2050')
