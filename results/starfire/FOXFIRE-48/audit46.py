from pathlib import Path
import re,json
for tag in ['A1','B1','B2','A2','B3','A3','A4','B4']:
 if tag+' validated 32' not in Path('campaign.log').read_text():continue
 log=Path(tag+'.log').read_text()
 e=json.load(open(tag+'.env'))
 active=tag[0]=='B'
 assert ('SF46_CONCURRENT' in e)==active and e['SF45_LOW']==e['SF45_MID']=='0'
 events=[tuple(map(int,m)) for m in re.findall(r'rows=(\d+) slots=(\d+) quad=(\d+) solo_key=(\d+)',log)]
 caps=[tuple(map(int,m)) for m in re.findall(r'capture rows=(\d+) batch=(\d+) quad=(\d+)',log)]
 assert events and caps
 assert all(q==(active and 8<r<32 and s>1) and k==(active and 8<r<32 and s==1) for r,s,q,k in events)
 assert not any(q and (not b or not active or r<=8 or r>=32) for r,b,q in caps)
 assert any(q for r,b,q in caps)==active
 print(tag,'solo rows',sorted(r for r,s,q,k in events if s==1),'multi rows',sorted(r for r,s,q,k in events if s>1),'quad captures',sum(q for r,b,q in caps))
