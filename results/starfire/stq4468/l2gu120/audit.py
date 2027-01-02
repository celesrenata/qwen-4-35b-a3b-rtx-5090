import json,hashlib,sys
from pathlib import Path
from validate import validate
assert __debug__
base=json.loads(Path('before.json').read_text())
for folder in [Path('.'),Path('placement')]:
    d=folder/(folder/'job.id').read_text().strip()
    logs=(d/'progress.log').read_text().splitlines()
    assert logs[-1].startswith('exit 0 ')
    for l in (folder/'lock').read_text().splitlines():
        h,k=l.split()
        assert k+': OK' in logs
        if not k.endswith(('basalt','.so')):assert hashlib.sha256((folder/Path(k).name).read_bytes()).hexdigest()==h
    for name in ('before.json','after.json'):
        state=json.loads((folder/name).read_text())
        assert state['smoke'] and state['ready']['ready'] and state['context']==262144
        assert all(state[k]==base[k] for k in base if k!='pid')
    for file in ('gold.json','inputs.json','queue16.json'):
        assert (folder/file).read_bytes()==(Path('../confidence120')/file).read_bytes()
    for path in sorted(d.glob('diag*/kernels')):
        lines=path.read_text().splitlines()
        down,=[l for l in lines if 'exl3_pair_bands_v8_dev_kernel' in l and l.endswith('_x64')]
        assert '282894c4_15_exl3_pair_w4_cu' in down and int(down.split()[0])>22000
        gu,=[l for l in lines if 'exl3_pair_bands_v8_dev_kernel' in l and l.endswith('_x32')]
        assert ('isolated_exl3' in gu)==path.parent.name.endswith(('-C','-isolated'))
    assert len(list(d.glob('diag*/kernels')))==(6 if folder.name else 4)
d=Path(Path('job.id').read_text().strip())
for file in ['timing','fixed0','fixed1','ncu.log']:
    lines=(d/file).read_text().splitlines()
    assert lines[-1]=='exact'
    plans=[l for l in lines if l.startswith('plan ')]
    assert len(plans)==2
    for line,n,r in zip(plans,[199,154],[768,512]):
        sizes=list(map(int,line.split()[7:]))
        assert len(sizes)==n and sum(sizes)==r
    assert [l for l in lines if l.startswith('graph ')]==[f'graph {m} {a} pdl {4*m}' for j in range(2) for m in range(2) for a in range(2)]
print('Checks passed for both jobs')
