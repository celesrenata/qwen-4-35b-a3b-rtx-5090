from pathlib import Path
import json,sys
assert __debug__
root=Path(sys.argv[1])
refs={}
for i,entry in enumerate('1-8 1-10 1-14 16-14 16-10 16-8 16-8 16-10 16-14 1-14 1-10 1-8'.split(),1):
    p=root/f'{i}-{entry}'
    slots,spec=map(int,entry.split('-'))
    w={8:8,10:12,14:16}[spec]
    actual=max(int(l.split()[1]) for l in (p/'draft.log').read_text().splitlines() if l.startswith('W '))
    assert actual==w,(p,actual)
    rows=[json.loads(l) for l in (p/'results.jsonl').read_text().splitlines()]
    assert len(rows)==(10 if slots==1 else 12)
    for row in rows:
        n=len(row['keys'])
        assert len(row['done'])==len(row['tokens'])==len(row['ttft'])==n
        for j,v in enumerate(row['tokens']):
            key=(n,row['trial'],row['keys'][j])
            assert len(v)=={-1:64,-2:96}.get(row['trial'],256)
            assert refs.setdefault(key,v)==v,(i,key)
    print(p.name,'width',actual,'exact')
