"""Recalculate measured paired rates from engine DONE and BGEN records."""
import csv,json,re,statistics as st
from pathlib import Path
from collections import defaultdict
assert __debug__
def rows(f):return list(map(json.loads,f.read_text().splitlines()))
def compare(a,b):
    return f'{a:.2f} {b:.2f} {(b/a-1)*100:+.2f}%'
def q95(v):return sorted(v)[(len(v)*95-1)//100]
for suite in ['bench','wave','extended']:
    d=Path('raw')/suite
    if not d.exists():continue
    floors={}
    for f in sorted(d.glob('*-*.log')):
        log=f.read_text()
        assert 'INFO spill_experts=0 spill_total=10240' in log and 'quant=STQ_P1_N64' in log and 'kv=nvfp4' in log
        assert set(re.findall(r'^REUSED (\d+)',log,re.M))=={'0'}
        floors[f.stem]=int(re.search(r"KV floor's (\d+) MiB",log)[1])
    gpu=list(csv.reader((d/'gpu.csv').open()))
    print(suite,'floor MiB',floors,'max board MiB',max(int(r[-1]) for r in gpu),'peak C',max(float(r[4]) for r in gpu))
    if suite=='wave':
        data=rows(d/'waves.jsonl')
        assert len(data)==20
        for c in [1,4,8,16]:
            group=[v for v in data if v['c']==c and v['budget']==128]
            assert [v['arm'] for v in group]==['base','packed','packed','base']
            rates=[];times=[]
            for arm in ['base','packed']:
                pairs=[v for v in group if v['arm']==arm]
                rates.append(st.median(128*c/v['elapsed'] for v in pairs))
                t=[r['first']*1000 for v in pairs for r in v['rows']]
                times.extend([round(st.median(t),1),round(q95(t),1)])
            same=0
            for v in group:
                assert len(v['rows'])==c
                for r in v['rows']:
                    assert len(r['tokens'])==128 and r['done'][3]=='length' and 0<=r['first']<=r['end'] and 0<=r['adm']<=r['end']
                    if v['arm']=='packed':same+=r['tokens']==group[0]['rows'][r['slot']]['tokens']
            print('clients',c,'output/s incl prompt',compare(*rates),'first ms (median,p95)',times,'same',same,'/',2*c)
        continue
    grouped=defaultdict(list)
    for r in rows(d/'results.jsonl'):
        if not r['idx']:continue
        assert int(r['done'][2])==r['n'] and len(r['tokens'])==int(r['done'][1])
        grouped[r['cap'],r['n']].append(r)
    for (cap,n),g in grouped.items():
        arms=[[r for r in g if r['label'].endswith(arm)] for arm in ['base','packed']]
        assert len(arms[0])==len(arms[1]) and len(arms[0])>=2
        assert all(a['idx']==b['idx'] and a['cmd'][1:]==b['cmd'][1:] for a,b in zip(*arms))
        def median(fn):return [st.median(map(fn,k)) for k in arms]
        eq=sum(a['tokens']==b['tokens'] for a,b in zip(*arms))
        print(cap,n,'pairs',len(arms[0]),'same',eq,'lengths',sorted(set(len(r['tokens']) for r in g)),
              'MiB',median(lambda r:r['mib']),'PP',compare(*median(lambda r:n*1000/float(r['done'][3]))),
              'TG',compare(*median(lambda r:len(r['tokens'])*1000/float(r['done'][4]))),
              'wall s',compare(*median(lambda r:r['wall'])))
if Path('raw/reference/results.jsonl').exists():
    run=rows(Path('raw/extended/results.jsonl'))
    for ref in rows(Path('raw/reference/results.jsonl'))[1:]:
        group=[r for r in run if r['n']==ref['n'] and r['label'].endswith('packed')]
        assert len(group)==2 and group[0]['tokens']==group[1]['tokens']
        diffs=[i for i,(a,b) in enumerate(zip(group[0]['tokens'],ref['tokens'])) if a!=b]
        print('protected',ref['n'],'matching positions',256-len(diffs),'first difference',diffs[:1],
              'protected PP',round(1000*ref['n']/float(ref['done'][3]),2),'TG',round(256000/float(ref['done'][4]),2),'draft accepted/tried',ref['done'][6:8],group[0]['done'][6:8])
