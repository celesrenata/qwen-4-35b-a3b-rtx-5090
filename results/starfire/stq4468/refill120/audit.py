"""Independently check the locked inputs, engine settings, timings and recovery."""
import hashlib,json,math
from pathlib import Path
from validate import arms,verify
assert __debug__
root=Path(Path('job.id').read_text().strip())
verify(root)
progress=(root/'progress.log').read_text().splitlines()
assert progress[-1].startswith('exit 0 ')
for pair in Path('lock').read_text().splitlines():
    digest,key=pair.split()
    assert key+': OK' in progress
    if not key.endswith('/basalt'):
        assert hashlib.sha256(Path(Path(key).name).read_bytes()).hexdigest()==digest
for i,arm in enumerate(arms):
    path=root/f'{i}-{arm}'
    cmd=json.loads((path/'command.json').read_text())
    assert cmd[0]==('long/gather120/tile4Limit/bin/basalt' if arm=='base' else 'long/adapt120/v2/bin/basalt')
    assert '--greedy' in cmd
    for key,value in [('--max-running','16'),('--spec','8' if arm=='base' else '14'),
                      ('--drafter','dflash2'),('--suffix-draft','3'),('--prefill','2048'),('--kv','nvfp4'),
                      ('--max-context','4096'),('--expert-cache','10240'),('--prompt-cache','0')]:
        assert cmd[cmd.index(key)+1]==value
    lines=(path/'messages').read_text().splitlines()
    assert [l for l in lines if l.startswith('REUSED ')]==['REUSED 0']*360
    assert sum(l.startswith('BDONE ') for l in lines)==360
    assert not any(l.startswith(('ERR','BWAIT')) for l in lines)
    for line in (path/'results.jsonl').read_text().splitlines():
        r=json.loads(line)
        assert 0<r['elapsed']<math.inf
        req=r['requests']
        keys=[t['key'].rstrip('0123456789') for t in req]
        assert [keys.count(k) for k in ['code','edit','repeat']]==[len(req)//2,len(req)//4,len(req)//4]
        ends=[t['end'] for t in req]
        assert sorted(ends)==ends
        assert all(t['sent']>=0 for t in req)
        if r['mode']=='refill':
            ordered=sorted(req,key=lambda x:x['id'])
            for a,b in zip(req,ordered[r['clients']:]):
                assert a['slot']==b['slot'] and b['sent']>=a['end']
before,after=[json.loads(Path(name+'.json').read_text()) for name in ('before','after')]
assert all(before[k]==after[k] for k in before if k!='pid')
assert after['ready']['ready'] and after['smoke'] and after['context']==262144
print('1,280 timed outputs verified against frozen IDs. No prompt reuse. FOXFIRE restored.')
