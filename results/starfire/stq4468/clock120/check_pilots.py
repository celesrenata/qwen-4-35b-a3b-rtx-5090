from checkclock import *
from controlled import check
import hashlib
from validate import parse
for name in ['pilot','pilot1950']:
    p=Path(name)
    d=p/(p/'job.id').read_text().strip()
    assert (d/'progress.log').read_text().splitlines()[-1].startswith('exit 1 ')
    assert 'AssertionError' in (d/'progress.log').read_text()
    r=json.loads((d/'00-base/results.jsonl').read_text())
    check(r)
    lines=iter((d/'00-base/messages').read_text().splitlines())
    while not next(lines).startswith('READY '):pass
    for n in [64,96]:parse(lines,16,n,None)
    parse(lines,16,256,r['requests'])
    before,after=[json.loads((p/file).read_text()) for file in ['before.json','after.json']]
    assert after['smoke'] and all(before[k]==after[k] for k in before if k!='pid')
    print(name,measure(d,'00-base'))
d=Path(Path('job.id').read_text().strip())
assert (d/'selected').read_text().strip()==min((measure(d,x.name)[4],x.name) for x in d.glob('trial*-base'))[1]
assert (d/'post.txt').is_file()
for file in ['gpu-before.txt','gpu-after.txt']:
    assert any('Current Power Limit' in l and '575.00 W' in l for l in Path(file).read_text().splitlines())
