from pathlib import Path
from report import stats
import json,statistics
runs=[]
for name,order in [('job','ABBA'+'BAAB'),('confirm','BAAB'+'ABBA')]:
    root=Path(Path(name+'.id').read_text().strip())
    for i,arm in enumerate(order):
        tag='base' if arm=='A' else 'wide'
        d=root/f'{i}-{tag}'
        command=json.loads((d/'command.json').read_text())
        if not runs:args=command[1:]
        assert args==command[1:] and command[0]==('long/shared120/wide/bin/basalt' if tag=='base' else '/tmp/opencode/starfire/stq4468/long/ciq120.WiBDIa/bin/basalt')
        r=json.loads((d/'results.jsonl').read_text())
        assert len(r['requests'])==128
        runs.append((arm,r))
def rates(batch):
    return [stats([r for a,r in batch if a==arm])['rate'] for arm in 'AB']
print('| Block | Shared N64 | CompileIQ | Change |')
print('|---|---:|---:|---:|')
for label,group in [(f'{i//4+1} '+''.join(a for a,r in runs[i:i+4]),runs[i:i+4]) for i in range(0,16,4)]+[('First',runs[:8]),('Confirmation',runs[8:]),('All',runs)]:
    a,b=rates(group)
    print(f'| {label} | {a:.2f} | {b:.2f} | {(b/a-1)*100:+.3f}% |')
for arm in 'AB':
    group=[r for a,r in runs if a==arm]
    print(arm,'median t/s',statistics.median(stats([r])['rate'] for r in group))
    for kind in ['all','code','held']:
        print(arm,kind,stats(group,kind))
