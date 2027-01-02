from analyze import *
import csv
def counts(name):
 text=open(name+'.log').read()
 if 'sf31: warm ' in text:
  start,rest=text.split('sf31: warm ',1)
  text=start.replace('captured the batch','preloaded the batch')+rest
 lines=text.split('KV ledger: admitted 0 of 16 slots')
 rows=list(map(json.loads,open(name+'.jsonl')))
 assert len(lines)==len(rows)+2
 return {(a['k'],a['c'],a['r']):l.count('captured') for l,a in zip(lines[1:-1],rows) if not a['warm']}
names=sys.argv[1:]
sets=[counts(n) for n in names]
with open('captures.csv','w') as out:
 w=csv.writer(out)
 w.writerow(['Ki','streams','rotation']+names)
 for i in sorted(sets[0]):
  w.writerow([*i,*[s[i] for s in sets]])
print(names,[sum(s.values()) for s in sets])
print('Different capture counts in final pair',[(i,sets[-2][i],sets[-1][i]) for i in sorted(sets[0]) if sets[-2][i]!=sets[-1][i]][:8])
