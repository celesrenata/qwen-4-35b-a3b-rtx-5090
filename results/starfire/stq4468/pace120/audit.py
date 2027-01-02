"""Cross-check limits, releases and priority independently of the driver."""
import hashlib, json, math
from pathlib import Path
from validate import validate
assert __debug__
def audit(row):
    limit=row['clients']
    remaining=set(range(128))
    keys=json.loads(Path('queue16.json').read_text())
    arrivals=[0]*32+[tick*1.4 for tick in range(1,7) for _ in range(16)]
    streak=0
    completions=[]
    jumps=0
    high=0
    for j,r in enumerate(sorted(row['requests'],key=lambda t:t['id'])):
        now=r['reserved']
        assert all(math.isfinite(r[k]) for k in ['end','sent','first','adm'])
        completions=[t for t in completions if t>now]
        completions.append(r['end'])
        high=max(high,len(completions))
        assert len(completions)<=limit
        first=min(remaining)
        eligible=[k for k in sorted(remaining) if arrivals[k]<=min(now,arrivals[first]+1.400000001)]
        assert eligible and r['item'] in eligible
        expected=first
        if row['mode']=='priority':
            prefer_code=streak<3
            ranked=[k for k in eligible if keys[k].startswith('code')==prefer_code]
            if ranked:expected=ranked[0]
        assert r['item']==expected
        jumps+=expected!=first
        remaining.remove(expected)
        streak=streak+1 if keys[expected].startswith('code') else 0
    assert not remaining and high==limit and (jumps>0)==(row['mode']=='priority')
    return jumps
def main():
    root=Path(Path('job.id').read_text().strip())
    validate(root)
    progress=(root/'progress.log').read_text().splitlines()
    assert progress[-1].startswith('exit 0 ')
    for pair in Path('lock').read_text().splitlines():
        digest,key=pair.split()
        assert key+': OK' in progress
        if not key.endswith('/basalt'):
            assert hashlib.sha256(Path(Path(key).name).read_bytes()).hexdigest()==digest
        elif 'adapt120' in key:assert pair in Path('../latency120/lock').read_text().splitlines()
    ref=json.loads(next(Path('../latency120').glob('20*latency120/0/command.json')).read_text())
    for path in sorted(root.glob('*/command.json')):
        cmd=json.loads(path.read_text())
        assert cmd==ref
        for r in map(json.loads,(path.parent/'results.jsonl').read_text().splitlines()):
            print(path.parent.name,r['pace'],audit(r),'priority jumps')
            items=sorted(r['requests'],key=lambda t:t['id'])
            for x in items:
                if 'witness' not in x:continue
                slot,i,count=x['witness']
                other=items[i]
                assert other['slot']==slot and other['key'].startswith('code') and i<x['id']
                assert not x['key'].startswith('code') and x['id']>=16
                assert 0<count==sum(t<=x['reserved'] for t,n in other['bursts'])
                assert other['end']>=x['reserved']
                if x['release']=='progress':
                    assert sum(t<=x['sent'] for t,n in other['bursts'])>=count+r['pace']
                elif x['release']=='finished':assert other['end']<=x['sent']
                else:assert x['release']=='budget' and x['sent']-x['reserved']>=0.075
    before,after=[json.loads(Path(name+'.json').read_text()) for name in ('before','after')]
    assert all(before[k]==after[k] for k in before if k!='pid')
    assert after['ready']['ready'] and after['smoke'] and after['context']==262144
    print('768 timed completions exact and original runtime restored')
if __name__=='__main__':main()
