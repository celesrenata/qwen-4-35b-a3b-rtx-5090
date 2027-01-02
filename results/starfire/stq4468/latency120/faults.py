"""Negative controls for replay validity."""
from copy import deepcopy
from audit import audit
from controlled import check, Path, json
root=Path(Path('job.id').read_text().strip())
row=next(r for r in map(json.loads,(root/'0/results.jsonl').read_text().splitlines()) if r['mode']=='priority')
check(row)
audit(row)
for fault in ['wrong priority','wrong ID','wrong slot','wrong token','incomplete output','early submission']:
    sample=deepcopy(row)
    item=next(r for r in sample['requests'] if r['id']==9)
    if fault=='wrong priority':sample['mode']='fifo'
    if fault=='wrong ID':item['item']+=1
    if fault=='wrong slot':item['slot']=(item['slot']+1)%8
    if fault=='wrong token':item['tokens'][0]+=1
    if fault=='incomplete output':item['tokens'].pop()
    if fault=='early submission':item['sent']=0
    try:check(sample)
    except AssertionError:pass
    else:raise RuntimeError(fault)
print('Six invalid records rejected')
