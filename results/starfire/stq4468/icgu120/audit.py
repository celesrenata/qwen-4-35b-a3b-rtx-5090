from pathlib import Path
import hashlib,json
from validate import validate
assert __debug__
d=Path(Path('job.id').read_text().strip())
validate(d)
lines=(d/'progress.log').read_text().splitlines()
assert lines[-1].startswith('exit 0 ')
for l in Path('lock').read_text().splitlines():
    digest,name=l.split()
    assert name+': OK' in lines
    if 'confidence120' in name:assert l in Path('../confidence120/lock').read_text().splitlines()
    if not name.endswith(('basalt','.so')):
        assert hashlib.sha256(Path(Path(name).name).read_bytes()).hexdigest()==digest
before,after=[json.loads(Path(n+'.json').read_text()) for n in ['before','after']]
assert all(before[k]==after[k] for k in before if k!='pid')
assert after['smoke'] and after['ready']['ready'] and after['context']==262144
ref=json.loads(next(Path('../confidence120').glob('20*/*-joint/command.json')).read_text())
for path in d.glob('*/command.json'):
    args=json.loads(path.read_text())
    assert args[1:]==ref[1:]
    assert args[0]=='long/icgu120/'+('fixed' if path.parent.name=='0-capture' else 'isolated')+'/bin/basalt'
for path in sorted(d.glob('diag*/kernels')):
    records=path.read_text().splitlines()
    down,=[l for l in records if 'exl3_pair_bands_v8_dev_kernel' in l and l.endswith('_x64')]
    assert '282894c4_15_exl3_pair_w4_cu' in down and int(down.split()[0])>22000
    gu,=[l for l in records if 'exl3_pair_bands_v8_dev_kernel' in l and l.endswith('_x32')]
    assert ('clone_exl3' in gu)==path.parent.name.endswith('-C')
    assert ('282894c4_15_exl3_pair_w4_cu' in gu)==(not path.parent.name.endswith('-C'))
assert len(list(d.glob('diag*/kernels')))==6
for filename in ['timing','fixed0','fixed1','ncu.log']:
    rows=(d/filename).read_text().splitlines()
    assert rows[-1]=='exact'
    plans=[l for l in rows if l.startswith('plan ')]
    assert len(plans)==2
    for l,n,r in zip(plans,[199,154],[768,512]):
        sizes=list(map(int,l.split()[7:]))
        assert len(sizes)==n and sum(sizes)==r
    assert [l for l in rows if l.startswith('graph ')]==[f'graph {m} {a} pdl {4*m}' for j in range(2) for m in range(2) for a in range(2)]
print('Verified 1,408 requests, replay parity, live dispatch and FOXFIRE restoration')
