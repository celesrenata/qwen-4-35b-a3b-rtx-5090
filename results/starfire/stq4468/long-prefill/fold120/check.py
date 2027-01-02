import sys,json,statistics
from pathlib import Path
d=Path(sys.argv[1])
def check(cap):
    ref=d/f'check-{cap}-A'
    alt=d/f'check-{cap}-B'
    data=json.loads((ref/'tokens.json').read_text())
    assert [n for n,_ in data]==[2110,8353,16676,33537,66617] and all(len(t)==32 for _,t in data)
    assert len((ref/'rows.txt').read_text().splitlines())==30
    for key in ['tokens.json','rows.txt']:
        assert (ref/key).read_bytes()==(alt/key).read_bytes()
    print(cap,'exact')
assert __debug__
if len(sys.argv)>2:
    check(sys.argv[2])
    sys.exit()
for cap,ids in [(8192,(1,4)),(33536,(2,3))]:
    check(cap)
    sums=[]
    for i in ids:
        block=[]
        for arm in 'AB':
            root=d/f'{i}-{arm}'
            cmd=(root/'command').read_text().split()
            assert cmd[cmd.index('--prefill')+1]==str(cap)
            assert Path(cmd[cmd.index('--engine')+1]).parts[-3]==dict(A='tile4Limit',B='wave')[arm]
            doc=json.loads((root/'result.json').read_text())
            assert doc['power_limit']=='575 W' and str(doc['seed'])=='4468'
            rows=doc['results']
            assert [r['repetition'] for r in rows]==[1,2,3,4]
            assert all(r['prompt_tokens']==66617 and r['reused_tokens']==0 and 0<r['engine_tok_s']<1e6 for r in rows)
            block.append(statistics.mean(r['engine_tok_s'] for r in rows[1:]))
        print(i,block,100*(block[1]/block[0]-1))
        sums.append(block)
    a,b=map(statistics.mean,zip(*sums))
    print(cap,a,b,100*(b/a-1))
