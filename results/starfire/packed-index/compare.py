"""Verify every saved selection, distribution and emitted token against protected."""
import hashlib,json,sys,lzma
from pathlib import Path
from grade import grade
from tok import load
assert __debug__
v=Path('../longfix16k')
root,old,cont,clean,distributed,model=map(Path,sys.argv[1:])
tok=load(model)
def records(d,arm):
    return [json.loads(s) for s in (d/arm/'records.jsonl').read_text().splitlines()]
def digest(f):
    with f.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
out={}
for name,prev,path in [('main',old,root),('continuation',cont,root/'continuation'),('confirm',clean/'clean',root/'clean'),('distributed',distributed/'clean',root/'distributed')]:
    a=records(prev,'shared-protected')
    b=records(path,'shared-packed')
    assert [r['case'] for r in a]==[r['case'] for r in b]
    assert all(x['tokens']==y['tokens'] and x['blocks']==y['blocks'] for x,y in zip(a,b))
    n=sum(len(x['blocks']) for x in b)
    res=dict(cases=len(b),identical_sets=n,identical_tokens=sum(len(x['tokens']) for x in b))
    if name in ['main','continuation']:
        f=path/'shared-packed/scores.bin'
        assert f.stat().st_size==448*(12+248320*4)
        res['sha256']=digest(f)
        assert res['sha256']==digest(prev/'shared-protected/scores.bin')
        assert res['sha256']==(json.loads((v/'shared-protected.metrics.json').read_text())['scores.bin'] if name=='main' else next(line.split()[0] for line in (v/'continuation/scores.sha256').read_text().splitlines() if 'shared-protected/' in line))
    else:
        values={x['case']:tok.decode(x['tokens']).split('<|im_end|>')[0].strip() for x in b}
        scores=grade(values,json.loads((v/name/'answers.json').read_text()))
        assert values==json.loads((v/name/'shared-protected.json').read_text())['outputs']
        res.update(retrieval=sum(x['pass'] for k,x in scores.items() if k.startswith('fetch')),coding=sum(x['pass'] for k,x in scores.items() if k.startswith('code')))
    out[name]=res
    for r in b:del r['blocks']
    Path(name+'.json').write_text(json.dumps(b))
    print(name,res)
Path('accuracy.json').write_text(json.dumps(out,indent=2))
