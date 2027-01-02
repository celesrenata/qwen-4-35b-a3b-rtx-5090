from pathlib import Path
import json
def read(p):return [json.loads(x) for x in p.read_text().splitlines()]
paths=sorted(Path('data').glob('c[14]_*.jsonl'))
assert len(paths)==12
base=read(Path('data/c1_incumbent_a.jsonl'))
out=[]
for p in paths:
    rows=read(p)
    assert len(rows)==len(base)==24
    for a,r in zip(base,rows):
        assert all(a[k]==r[k] for k in ('length','i','finish','count','prompt'))
        if a['sha']!=r['sha']:
            out.append(dict(leg=p.stem,length=r['length'],index=r['i'],prompt_tokens=r['prompt'],completion_tokens=r['count'],ref_sha=a['sha'],actual_sha=r['sha']))
assert len(out)==5 and {r['leg'] for r in out}=={'c4_incumbent_b'}
s=json.loads(Path('data/server-verified.json').read_text())
assert len(s)==24 and all(r['counts_verified'] and not r['reuse_tokens'] for r in s)
assert read(Path('data/restoration.jsonl'))[-1]['verdict']=='RESTORED'
print(json.dumps(dict(verdict='NO_GO',timing_valid=False,measured_requests=288,incumbent_mismatches=out),indent=2))
