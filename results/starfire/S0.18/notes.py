import json,gzip,re
with gzip.open('/root/integ/ink/work/work-qwen4.jsonl.gz') as f:
 for line in f:
  r=json.loads(line)
  if r['test']!='toolcall':continue
  m=r['body']['messages']
  notes=[s for x in m if x['role']=='tool' for s in x['content'].splitlines() if re.match(r'^# [A-Z_-]+: ',s)]
  print(json.dumps([r['id'],m[-1]['content'],notes,(len(m)-2)//4]))
