"""Aggregate measured queue-to-last-token throughput across simultaneous 4K-prompt requests."""
from metrics import *
from math import ceil
d=Path('raw/wave')
rows=read(d/'waves.jsonl')
assert len(rows)==20 and all(r['cmd'][1:]==rows[0]['cmd'][1:] for r in rows)
out={}
for c in [1,4,8,16]:
    g=[r for r in rows if r['budget']==128 and r['c']==c]
    assert [r['arm'] for r in g]==['fp32','fixed','fixed','fp32']
    for r in g:
        assert [x['slot'] for x in r['rows']]==list(range(c))
        assert all(len(x['tokens'])==128 and x['done'][3]=='length' and 0<=x['adm']<=x['end'] and 0<=x['first']<=x['end']<=r['elapsed'] for x in r['rows'])
        log=(d/f"{r['rep']}-{r['arm']}.log").read_text()
        assert 'INFO spill_experts=0 spill_total=10240' in log and 'quant=STQ_P1_N64' in log and 'kv=nvfp4' in log
    pairs=[diff(a['tokens'],b['tokens']) for i,j in [(0,1),(3,2)] for a,b in zip(g[i]['rows'],g[j]['rows'])]
    groups=[[r for r in g if r['arm']==a] for a in ['fp32','fixed']]
    rates=[[128*c/r['elapsed'] for r in group] for group in groups]
    times=[sorted(x['first']*1000 for r in group for x in r['rows']) for group in groups]
    metrics=out[c]=dict(throughput=delta(*map(median,rates)),rates=rates,
        first_ms=delta(*map(median,times)),p95_ms=delta(*(t[ceil(.95*len(t))-1] for t in times)),
        exact=sum(p['first']==None for p in pairs),pairs=pairs)
    print(c,metrics['exact'],len(pairs),metrics['throughput'],metrics['first_ms'])
Path('waves.json').write_text(json.dumps(out,indent=2))
