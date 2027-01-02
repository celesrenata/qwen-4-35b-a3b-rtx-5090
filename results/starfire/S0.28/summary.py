from longreport import read,stats
import json,statistics as st
def audit(key):
 rows=read(key)
 words={x['j']:x['ids'] for x in read('target')}
 diffs=[]
 for x in rows:
  ref=words[x['j']]
  if ref!=x['ids']:
   i=next((j for j,(a,b) in enumerate(zip(ref,x['ids'])) if a!=b),min(len(ref),len(x['ids'])))
   diffs.append((x['j'],x['r'],i,ref[i:i+3],x['ids'][i:i+3]))
 import re
 text=open(key+'.log').read()
 sizes=re.findall(r'expert cache (\d+) -> (\d+) slots',text)
 assert sizes and all(a==b=='10240' for a,b in sizes)
 print(key,'matches',len(rows)-len(diffs),'of',len(rows),'tokens',sum(len(x['ids']) for x in rows),'mismatches',diffs)
 return rows
def main():
 a,b=map(audit,['df','tuned'])
 assert len(a)==len(b)==42
 print('level,df_decode,dspine_decode,delta_pct,df_prefill,dspine_prefill,df_req_s,dspine_req_s,df_accept,dspine_accept')
 for i in range(7):
  data=[[x for x in v if x['j']//3==i] for v in [a,b]]
  p,q=map(stats,data)
  print(','.join(map(str,[1024*2**[0,2,4,5,6,7,8][i],p[0],q[0],round(100*(q[0]/p[0]-1),1),p[3],q[3],*[round(st.mean(x['dt'] for x in v),4) for v in data],p[2],q[2]])))
if __name__=='__main__':main()
