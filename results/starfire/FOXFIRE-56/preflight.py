from common21 import tok
from policy import parse
import json
cases=json.load(open('manifest.json'))
for c in cases:
 if c['tools']:
  name,args=c['answer']
  ans='<tool_call>\n<function='+name+'>\n'+''.join(f'<parameter={k}>\n{v}\n</parameter>\n' for k,v in args.items())+'</function>\n</tool_call>'
 else:ans=json.dumps(c['answer'])
 ids=tok.encode(('' if c['effort']=='off' else 'test</think>')+ans,parse_special=True)
 assert parse(tok,c,ids)==(True,True,c['answer']),c['name']
 assert not parse(tok,c,tok.encode('{}',parse_special=True))[1]
print('parser checks',len(cases))
