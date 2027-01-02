from common21 import tok
from policy import parse
import json
rows=list(map(json.loads,open('output.jsonl')))[1:]
cases={c['name']:c for c in json.load(open('manifest.json'))}
ref={r['name']:r for r in rows if r['mode']=='fixed'}
matched=identical=0
for r in rows:
 c=cases[r['name']]
 valid,reliable,value=parse(tok,c,r['ids'])
 assert (valid,reliable,value)==(r['valid'],r['reliable'],r['value'])
 if r['mode']=='adaptive':
  matched+=1
  identical+=int(r['ids']==ref[r['name']]['ids'])
 if value!=c['answer']:print(r['mode'],r['name'],str(value)[:160],c['answer'])
print('adaptive token matches',identical,'/',matched)
