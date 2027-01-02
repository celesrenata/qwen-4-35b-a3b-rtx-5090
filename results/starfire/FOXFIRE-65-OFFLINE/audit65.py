"""Read-only audit of direct trial and shared D4 evidence. No serving or submission."""
from pathlib import Path
import json,collections
def load(p):return json.loads(p.read_text())
def audit(d):
    result=load(d/'result.json')
    rows=[json.loads(l) for l in (d/'slots.jsonl').read_text().splitlines()[1:]]
    live={};blocks=[];block=[]
    for expected,row in enumerate(rows,1):
        seq,ts,i,busy,rid,count,entered=row
        assert seq==expected and 0<=i<16 and ts>=entered
        if busy:
            assert i not in live and rid not in live.values()
            live[i]=rid
        else:assert live.pop(i)==rid
        assert len(live)==count
        block.append(row)
        if not live:blocks.append(block);block=[]
    assert not live
    candidates=[b for b in blocks if len({x[4] for x in b})==17]
    assert len(candidates)==1
    b=candidates[0]
    owners=list(dict.fromkeys(x[4] for x in b))
    last=next(x for x in b if x[4]==owners[-1])
    prior=[x for x in b if x[2]==last[2] and x[1]<last[1] and not x[3]][-1]
    a=result['admission'];h=result['seventeen']
    assert a['passed'] and max(x[5] for x in b)==16 and last[6]<=prior[1]<last[1]
    assert h['statuses']==[200]*17
    return dict(peak=16,requests=17,slot_index=last[2],wait_ms=round((last[1]-last[6])/1e6,3),
        ms_since_release=round((last[1]-prior[1])/1e6,3),previous_owner_resumed=any(x[4]==prior[4] and x[3] and x[1]>prior[1] for x in rows),
        reentries=a['reentries'],http_first_finish_s=h['first_finish_after_s'],http_last_first_token_s=h['last_first_token_after_s'],
        failed_checks=[k for k,v in result['checks'].items() if not v],post_cancel_200=result['cancel']['after_cancel_statuses'].count(200),
        cancelled=sum(result['cancel']['cancelled']),other_requests_ok=all(result['cancel']['others_ok']))
def collect():
    out={}
    for d in sorted(Path('runs').glob('*direct*')):
        if (d/'result.json').exists():out[d.name]=audit(d)
    d=Path('runs/shared-d4')
    for i in (1,2):
        if not (d/f'candidate{i}.json').exists():continue
        scores=[next(iter(load(d/f'{tag}{i}.json').values())) for tag in ('grade','candidate')]
        old,new=scores
        assert len(old)==8 and set(old)==set(new)
        out[f'd4_{i}']=dict(original=sum(v['success'] for v in old.values()),candidate=sum(v['success'] for v in new.values()),total=len(new),changed_flags=[old[k]['hard'] for k in old if old[k]['success']!=new[k]['success']])
    return out
if __name__=='__main__':print(json.dumps(collect(),indent=2))
