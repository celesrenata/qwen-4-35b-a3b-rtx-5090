from tok import load
import json,sys
t=load(sys.argv[1])
rows=list(map(json.loads,open('results.jsonl')))
for i,(name,r) in enumerate(json.load(open('report.json')).items(),2):
    j=r['pairs']['protected-refine']['first_token']
    a,b,c=[x['tokens'] for x in rows if x['idx']==i]
    assert a==b
    print(name,j,repr(t.decode(a[j-8:j])),repr(t.decode(a[j:j+14])),repr(t.decode(c[j:j+14])))
