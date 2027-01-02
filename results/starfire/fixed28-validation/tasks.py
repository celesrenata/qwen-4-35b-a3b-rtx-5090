from pathlib import Path
import json,sys
v=Path('../longfix16k')
sys.path.insert(0,str(v.resolve()))
from grade import grade
from tok import load
assert __debug__
tok=load(sys.argv[2])
for suite in sys.argv[3:]:
    src=v/('confirm' if suite=='clean' else suite)
    answers=json.loads((src/'answers.json').read_text())
    runs={}
    for arm in ('fp32','fixed'):
        d=Path(sys.argv[1])/suite/('shared-'+arm)
        args=json.loads((d/'command.json').read_text())[1:-1]
        if not runs:flags=args
        assert args==flags
        rows=list(map(json.loads,(d/'records.jsonl').read_text().splitlines()))
        tokens={x['case']:x['tokens'] for x in rows}
        assert len(tokens)==len(rows)==24
        text={k:tok.decode(t).split('<|im_end|>')[0].strip() for k,t in tokens.items()}
        g=grade(text,answers)
        runs[arm]=dict(tokens=tokens,text=text,grades=g)
        print(suite,arm,'retrieval',sum(r['pass'] for k,r in g.items() if k.startswith('fetch')),'coding',sum(r['pass'] for k,r in g.items() if k.startswith('code')))
    print('changed outputs',[k for k in answers if runs['fp32']['tokens'][k]!=runs['fixed']['tokens'][k]])
    Path(suite+'.json').write_text(json.dumps(runs,indent=2))
