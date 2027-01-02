"""Cross-check process settings, fixed controls, measured requests and restoration."""
from pathlib import Path
import hashlib,json,math
assert __debug__
ref={}
count=0
for suffix,folder in [('adaptive120','.'),('adaptedit','transition'),('adaptneural','v2')]:
    d,=Path('.').glob('20*-starfire-'+suffix)
    f=Path(folder)
    fixture=json.loads((f/'inputs.json').read_text())
    assert (d/'progress.log').read_text().splitlines()[-1].startswith('exit 0 ')
    for line in (f/'lock').read_text().splitlines():
        sha,key=line.split()
        if not key.endswith('/basalt'):assert hashlib.sha256((f/Path(key).name).read_bytes()).hexdigest()==sha
        assert key+': OK' in (d/'progress.log').read_text()
    for p in d.glob('*/command.json'):
        seq,slots,arm=p.parent.name.split('-')
        cmd=json.loads(p.read_text())
        assert cmd[0]==('long/gather120/tile4Limit/bin/basalt' if arm!='adaptive' else
            'long/adapt120/'+('v2/' if folder=='v2' else '')+'bin/basalt')
        for key,value in [('--max-running',slots),('--spec','8' if arm=='base' else '14'),
                          ('--suffix-draft','3'),('--drafter','dflash2'),('--kv','nvfp4'),
                          ('--max-context','4096'),('--prompt-cache','0'),('--expert-cache','10240')]:
            assert cmd[cmd.index(key)+1]==value
        for row in map(json.loads,(p.parent/'results.jsonl').read_text().splitlines()):
            assert math.isfinite(row['elapsed']) and row['elapsed']>0
            assert all(0<t<=row['elapsed'] for t in row['ttft'].values())
            n=len(row['keys'])
            if row['trial']<0:continue
            if n>1:
                kinds=[k.rstrip('0123456789') for k in row['keys']]
                assert kinds.count('code')==n//2 and kinds.count('edit')==kinds.count('repeat')==n//4
            for key,ids in zip(row['keys'],row['tokens']):
                if folder!='.':
                    ident=(n,row['trial'],key,tuple(fixture[key]))
                    assert ref.setdefault(ident,ids)==ids,(p,key)
                count+=1
assert count==3*6*(12+4*4+16*4)
assert Path('transition/inputs.json').read_bytes()==Path('v2/inputs.json').read_bytes()
before,after=[json.loads(Path(f).read_text()) for f in ('before-adaptive120.json','after.json')]
assert after['ready']['ready'] and after['smoke'] and after['context']==262144
assert all(after[key]==value for key,value in before.items() if key!='pid')
print(count,'timed outputs checked across all runs. Runtime restored.')
