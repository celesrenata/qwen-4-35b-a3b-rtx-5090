"""Prove that corrupt records fail the offline gate."""
from refill import check, Path, json
from copy import deepcopy

root = Path(Path('job.id').read_text().strip())
records = [json.loads(line) for line in (root/'0-base/results.jsonl').read_text().splitlines()]
original = next(r for r in records if r['clients']==4 and r['mode']=='refill')
check(original)
for fault in ['id','token','finish','timing','slot','missing']:
    row = deepcopy(original)
    seq = row['requests']
    replacement = next(t for t in seq if t['id']==4)
    if fault=='id':
        replacement['id']=1
    if fault=='token':
        replacement['tokens'][0]+=1
    if fault=='finish':
        replacement['done'][3]='stop'
    if fault=='timing':
        replacement['sent']=0
    if fault=='slot':
        replacement['slot']=(replacement['slot']+1)%4
        replacement['done'][1]=str(replacement['slot'])
    if fault=='missing':
        seq.pop()
    try:
        check(row)
    except AssertionError:
        continue
    raise RuntimeError('accepted corrupt record '+fault)
print('Six corrupt records rejected')
