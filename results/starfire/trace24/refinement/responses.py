"""Paired generation checks, with answers evaluated independently of exact output equality."""
import sys,json
from pathlib import Path
from itertools import zip_longest
v=Path('../../longfix16k')
p=Path('../../packed-index')
sys.path.insert(0,str(v.resolve()))
from grade import grade
from tok import load
assert __debug__
root=Path(sys.argv[1])
tok=load(sys.argv[2])
def job(d,name='job'):return root/(d/(name+'.id')).read_text().strip()
def read(f):return list(map(json.loads,f.read_text().splitlines()))
def compare(a,b):
    pairs=list(zip_longest(a,b))
    assert a and b
    return dict(reference_length=len(a),split_length=len(b),same_positions=sum(x==y for x,y in pairs),
        first_difference=next((i for i,(x,y) in enumerate(pairs) if x!=y),None))
for suite in sys.argv[3:]:
    if suite=='extended':
        long=read(p/'raw/extended/results.jsonl')
        protected=read(p/'raw/reference/results.jsonl')
        split=read(job(Path('.'))/'bench/results.jsonl')
        assert len(split)==4
        report={}
        for i,n in enumerate([4096,32768,131072,258048]):
            group={'stock':long[4+i],'protected':protected[i],'p28':long[i],'refine':split[i]}
            assert long[i]['tokens']==long[12+i]['tokens']
            assert long[4+i]['tokens']==long[8+i]['tokens']
            for r in group.values():
                assert r['cmd'][1:]==split[i]['cmd'][1:] and r['n']==n
                assert len(r['tokens'])==(256 if i else 64)
            values={k:r['tokens'] for k,r in group.items()}
            comparisons={k:compare(ids,values['refine']) for k,ids in values.items() if k!='refine'}
            report[n]=dict(comparisons=comparisons,tokens=values,text={k:tok.decode(ids) for k,ids in values.items()})
            print(suite,n,comparisons)
        Path('long-output.json').write_text(json.dumps(report,indent=2))
        continue
    folder=v/('confirm' if suite=='clean' else suite)
    paths={'stock':job(folder)/'clean/shared-base','protected':job(folder)/'clean/shared-protected',
        'p28':job(p,'accuracy')/suite/'shared-packed','refine':job(Path('.'))/suite/'shared-split'}
    answers=json.loads((folder/'answers.json').read_text())
    results={}
    for label,d in paths.items():
        args=json.loads((d/'command.json').read_text())
        if label=='stock':flags=args[1:-1]
        assert flags==args[1:-1]
        rows=read(d/'records.jsonl')
        assert len(rows)==24
        tokens={r['case']:r['tokens'] for r in rows}
        values={k:tok.decode(t).split('<|im_end|>')[0].strip() for k,t in tokens.items()}
        grades=grade(values,answers)
        results[label]=dict(tokens=tokens,outputs=values,grades=grades)
        print(suite,label,'retrieval',sum(r['pass'] for k,r in grades.items() if k.startswith('fetch')),
              'labels',sum(r.get('matches',0) for r in grades.values()),
              'code',sum(r['pass'] for k,r in grades.items() if k.startswith('code')))
    candidate=results['refine']
    for label in ('stock','protected','p28'):
        ctrl=results[label]
        delta={k:compare(t,candidate['tokens'][k]) for k,t in ctrl['tokens'].items()}
        ctrl['comparison']=delta
        print(label,'changed',[(k,r['first_difference']) for k,r in delta.items() if r['first_difference']!=None],
            'outcome changes',[k for k in answers if ctrl['grades'][k]['pass']!=candidate['grades'][k]['pass']])
    Path(suite+'-output.json').write_text(json.dumps(results,indent=2))
