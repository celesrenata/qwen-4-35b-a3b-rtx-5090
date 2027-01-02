from pathlib import Path
import json,re,statistics as s
p=Path('s016/verified')
log=(p/'actual_draft_parity.unitlog').read_text()
assert json.loads((p/'restoration.jsonl').read_text().splitlines()[-1])['verdict']=='RESTORED'
assert 'status=0/SUCCESS' in log and 'differing: 0 of 22' in log
for t in (8,32,128,320):
 pairs=re.findall(r'bench T='+str(t)+r' (\S+): ([\d.]+) us',log)
 assert [n for n,v in pairs]==['dyn_conv2_add+wg_norm_pack','dyn_conv2_add_norm_pack','dyn_conv2_add_norm_pack','dyn_conv2_add+wg_norm_pack']*5
 x=[float(v) for n,v in pairs]
 a=[(x[i]+x[i+3])/2 for i in range(0,20,4)]
 b=[(x[i+1]+x[i+2])/2 for i in range(0,20,4)]
 print(t,round(s.median(a),3),round(s.median(b),3),round(100*s.median(1-y/z for z,y in zip(a,b)),2),sum(y<z for z,y in zip(a,b)))

