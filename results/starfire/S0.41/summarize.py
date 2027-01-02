import csv,statistics as st
rows=[list(map(int,r)) for r in list(csv.reader(open('replay.csv')))[1:]]
assert len(rows)==128
for k in (16,64,128,256):
 d={(i,h,s):(f,r,m) for n,s,i,h,f,r,m in rows if n==k}
 print(k,'max CLOCK error %',round(max(abs(d[1,1,s][0]/d[1,1,s][2]-1)*100 for s in range(4)),3))
 for i,h in sorted(set(x[:2] for x in d)):
  def change(j):
   return [round(100*(d[i,h,s][j]/d[1,1,s][j]-1),2) for s in range(4)]
  print(i,h,round(st.mean(change(0)),2),round(st.mean(change(1)),2))
