from audit import *
rows=fetch('candidate')[16:]
for tag in 'CD':
 a=[r for r in rows if r['tag']==tag and r['arm']=='low']
 b=[r for r in rows if r['tag']==tag and r['arm']=='focus']
 if b:print(tag,len(a),len(b),'hits',sum(r['cache']>0 for r in b),'fraction',round(sum(r['cache'] for r in b)/sum(r['pp'] for r in b),5),'sec',round(sum(r['dt'] for r in a),1),round(sum(r['dt'] for r in b),1),'max gen',max(r['usage']['completion_tokens'] for r in b))
