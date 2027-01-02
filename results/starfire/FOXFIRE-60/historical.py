from observations import read
from collections import Counter
table={(t['mode'].split('-')[4],t['ledger']):t for t in read('../FOXFIRE-59/replay/trace.jsonl')}
c=Counter()
for t in read('trace.jsonl'):
 a,e,k,w,g,i=t['mode'].split('-')
 if (a,e,k,w)!=('F','low','256','16'):continue
 ref=table[g,t['ledger']]
 c[g,t['key']==ref['key'],t['ids']==ref['ids']]+=1
print('Group, matched historical prompt and token ids',c)
