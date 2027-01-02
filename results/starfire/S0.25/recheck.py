from baseline import *
start([native]+c.args[1:],SF25_CAPTURE='')
try:
 with open('recheck.jsonl','w') as log:
  for x in map(json.loads,open('rounds.jsonl')):
   j=x['j'];n=x['keep']+1
   pre=x['generated'][:-n];ids=prompts[j]+pre
   assert len(ids)==x['pos']+1 and ids[-1]==x['anchor']
   gen(ids,n)
   independent=c.readto('DONE')
   print(json.dumps(dict(j=j,r=x['r'],native=independent,match=independent==x['generated'][-n:])),file=log,flush=True)
finally:stop()
