from replay import replay,load,check,json,sys,Path
assert __debug__
arms=['base','adaptive','adaptive','base']
def verify(root):
    for i,arm in enumerate(arms):
        path=root/f'{i}-{arm}'
        messages=path/'messages'
        info=messages.read_text()
        assert 'continuous=1' in info and 'spill_experts=0 spill_total=10240' in info
        rows=[json.loads(l) for l in (path/'results.jsonl').read_text().splitlines()]
        assert len(rows)==4
        plans=[]
        for c in ([16,4] if i>=2 else [4,16]):
            keys=load(f'queue{c}')
            plans.extend([(keys[:c],c,'wave',n) for n in [64,96]])
            for mode in (['refill','wave'] if i>=2 else ['wave','refill']):
                plans.append((keys,c,mode,256))
        measured=(r for r in replay(messages,plans) if r['n']==256)
        for r,raw in zip(rows,measured,strict=True):
            check(r)
            assert (r['mode'],r['clients'])==(raw['mode'],raw['clients'])
            for a,b in zip(r['requests'],raw['requests'],strict=True):
                assert all(a[k]==b[k] for k in ['id','key','slot','tokens','done'])
        print(path.name,'320 exact timed completions')
if __name__=='__main__':verify(Path(sys.argv[1]))
