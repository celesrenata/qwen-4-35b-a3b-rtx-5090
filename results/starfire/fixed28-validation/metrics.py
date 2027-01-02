"""Paired measurement summaries from the frozen benchmark and continuation logs."""
from pathlib import Path
from statistics import median
import json,sys,re
from collections import defaultdict
from itertools import zip_longest
assert __debug__
def read(path):return list(map(json.loads,path.read_text().splitlines()))
def delta(a,b):
    return dict(fp32=a,fixed=b,percent=(b/a-1)*100)
def diff(a,b):
    return dict(lengths=[len(a),len(b)],first=next((i for i,(x,y) in enumerate(zip_longest(a,b)) if x!=y),None),
                equal=sum(x==y for x,y in zip(a,b)))
def calc(suite,root):
    rows=read(root/'results.jsonl')
    long=suite=='long'
    expected=['fp32_long','fixed_long','fixed_short','fp32_short'] if long else ['fixed','fp32','fp32','fixed','fp32','fixed','fixed','fp32']
    names=json.load(open('../continuations1024/manifest.json'))['labels']
    bycase=defaultdict(dict)
    floors={}
    for i,tag in enumerate(expected):
        label=f'{i}-{tag}'
        file=root/(label+'.log')
        log=file.read_text()
        assert 'INFO spill_experts=0 spill_total=10240' in log and 'quant=STQ_P1_N64' in log and 'kv=nvfp4' in log
        group=[r for r in rows if r['label']==label]
        assert set(re.findall(r'^REUSED (\d+)',log,re.M))=={'0'}
        assert [x['idx'] for x in group]==list(range(8 if long else 10 if i<4 else 7))
        floors[label]=int(re.search(r"KV floor's (\d+) MiB",log)[1])
        for row in group:
            j=row['idx']
            arm=tag.split('_')[0]
            assert row['cmd'][0].endswith('/shared/'+arm)
            assert len(row['tokens'])==int(row['done'][1]) and int(row['done'][2])==row['n']
            assert int(row['cap'])==(262144 if long or i<4 else 20480)
            if not j:continue
            case=tag.split('_')[1]+'-'+names[j] if long else f'{i//2}-{j}'
            assert arm not in bycase[case]
            bycase[case][arm]=row
    pairs={};groups=defaultdict(list)
    for name,d in bycase.items():
        a,b=d['fp32'],d['fixed']
        assert a['cmd'][1:]==b['cmd'][1:] and a['idx']==b['idx'] and a['n']==b['n']
        pairs[name]=diff(a['tokens'],b['tokens'])
        costs=lambda f:delta(f(a),f(b))
        pairs[name].update(pp=costs(lambda x:x['n']*1000/float(x['done'][3])),
                           tg=costs(lambda x:len(x['tokens'])*1000/float(x['done'][4])),
                           wall=costs(lambda x:x['wall']),mib=costs(lambda x:x['mib']))
        groups[f"{a['cap']}/{a['n']}"].append(pairs[name])
    metrics={}
    for key,g in groups.items():
        item=metrics[key]=dict(pairs=len(g),exact=sum(v['first']==None for v in g))
        for field in ('pp','tg','wall','mib'):
            item[field]=delta(*[median(v[field][arm] for v in g) for arm in ('fp32','fixed')])
            item[field]['paired_percent']=median(v[field]['percent'] for v in g)
            item[field]['range']=[min(v[field]['percent'] for v in g),max(v[field]['percent'] for v in g)]
        print(key,len(g),item['exact'],*[f"{k} {v['fp32']:.2f}/{v['fixed']:.2f} ({v['percent']:+.2f}%)" for k,v in item.items() if k in ('pp','tg','mib')])
    history={}
    if long:
        for arm in ['fp32','fixed']:
            history[arm]={name:diff(bycase['long-'+name][arm]['tokens'],bycase['short-'+name][arm]['tokens']) for name in names[3:]}
            print(arm,'across histories',history[arm])
        for key,v in pairs.items():print(key,v['lengths'],v['first'],v['equal'])
    return dict(metrics=metrics,pairs=pairs,history=history,kv_floor_mib=floors)
if __name__=='__main__':
    for suite in sys.argv[1:]:
        Path(suite+'.json').write_text(json.dumps(calc(suite,Path('raw')/suite),indent=2)+'\n')
