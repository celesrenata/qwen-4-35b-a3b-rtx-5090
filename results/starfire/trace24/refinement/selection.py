"""Compare actual sampled ID lists with archived control bitsets."""
import json,lzma,sys,hashlib
from pathlib import Path
root=Path(sys.argv[1])/'shared-split'
v=Path('../../longfix16k')
cases=json.loads((v/'prompts.json').read_text())
rows=list(map(json.loads,(root/'records.jsonl').read_text().splitlines()))
assert [r['case'] for r in rows]==list(cases)
sets=bytearray()
for row in rows:
    ids=row['blocks']
    for p in [4095,8191,12287,*range(16368,16383+int(row['case'].startswith('score')))]:
        for l in range(10):
            group=ids.pop(f'{l}:{p}')
            assert len(group)==len(set(group))==512
            assert 0<=min(group)<=max(group)<(p+1)//4
            sets+=sum(1<<b for b in group).to_bytes(512,'little')
    assert not ids
assert len(sets)==4570*512
for arm in ('shared-base','shared-protected'):
    f=v/'sets'/arm
    if f.with_suffix('.same').exists():f=f.parent/f.with_suffix('.same').read_text().strip()
    assert sets==lzma.decompress(f.with_suffix('.xz').read_bytes())
print('4570 sampled block sets identical to archived shared and protected',hashlib.sha256(sets).hexdigest())
