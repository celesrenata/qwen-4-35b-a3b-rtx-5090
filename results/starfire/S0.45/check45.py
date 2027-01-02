import json,sys,statistics
from pathlib import Path
for a,b in [('A1','B1'),('A2','B2')]:
 if a+' validated 44' not in Path('campaign.log').read_text() or b+' validated 44' not in Path('campaign.log').read_text():continue
 def get(tag):
  e=json.load(open(tag+'.env'))
  assert (e['SF45_LOW'],e['SF45_MID'])==(('0','0') if tag.startswith('A') else ('1','2'))
  return [x for x in map(json.loads,open(tag+'.jsonl')) if not x['warm']]
 r,s=get(a),get(b)
 assert all(i['ids']==j['ids'] and i['prompt_hash']==j['prompt_hash'] for i,j in zip(r,s))
 for c in (1,4,None):
  def rate(run):
   waves=[i for i in run if not c or i['c']==c]
   return sum(i['count'] for i in waves)/sum(i['sec'] for i in waves)
  print(a,b,c,rate(r),rate(s),100*(rate(s)/rate(r)-1))
