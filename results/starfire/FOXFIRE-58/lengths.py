from common21 import encode
import gzip,json
for c in json.load(open('cases.json')):
 if c['name'].startswith('all-'):
  b=json.load(gzip.open(c['name']+'.gz'))
  n=len(encode(b))
  print(c['name'],n,b['max_tokens'],262144-n-8)
