import re,collections
rows=list(map(int,re.findall(r'sf31: rows (\d+)',open('pilot.log').read())))
assert len(rows)>50,len(rows)
for step in (1,2,4,8):
 counts=collections.Counter(x if x<=16 else x//step*step for x in rows)
 ranked=sorted(counts,key=lambda i:(-counts[i],i))
 open('heat%d.txt'%step,'w').write(' '.join(map(str,ranked)))
 print(step,len(rows),len(counts),ranked[:10],sum(counts[i] for i in ranked[:40])/len(rows))
