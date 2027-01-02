from common21 import tok
import json,gzip,re
prompts=json.load(gzip.open('ladder.gz'))
for x in map(json.loads,open('target.jsonl')):
 if x['r']<0 or x['j']%3:continue
 h=str(tok.decode(prompts[x['j']][:48]))
 s=str(tok.decode(x['ids']))
 key=re.search(r'incident ID is ([a-f0-9]+)',h)[1]
 print(x['prompt'],key,key in s,s[:28])

