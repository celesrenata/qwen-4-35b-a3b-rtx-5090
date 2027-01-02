"""Reconstruct the failed medium-prompt fold from raw IDs."""
from controlled import Path,json,gold
from validate import parse
root=Path('rejected')
job=root/(root/'job.id').read_text().strip()
assert 'exit 1 ' in (job/'progress.log').read_text()
for name in ['0-base','1-192']:
    p=job/name
    row=json.loads((p/'results.jsonl').read_text())
    lines=iter((p/'messages').read_text().splitlines())
    while not next(lines).startswith('READY '):pass
    for n in [64,96]:parse(lines,16,n,None)
    parse(lines,16,256,row['requests'])
    bad=[r for r in row['requests'] if r['tokens']!=gold[r['key']]]
    hits=[l for l in (p/'engine.log').read_text().splitlines() if l.startswith('STARFIRE paced ')]
    assert all(r['key'].startswith('edit') for r in bad)
    assert (len(hits),len(bad))==((0,0) if name=='0-base' else (30,26))
    print(name,len(hits),'extended folds,',len(bad),'mismatches')
