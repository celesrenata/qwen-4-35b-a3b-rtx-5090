from common21 import *
import os,collections
for tag in 'CD':
 f=tag+'-inputs.gz';n=collections.Counter()
 with gzip.GzipFile(f+'.new','wb',mtime=0) as w:
  for r in map(json.loads,gzip.open(f)):
   length=len(encode(r['body']));assert length+12296<=262144
   n[length-r['tokens']]+=1;r['tokens']=length
   w.write((json.dumps(r,sort_keys=True)+'\n').encode())
 assert sum(n.values())==155
 os.replace(f+'.new',f);print(tag,n,flush=True)
