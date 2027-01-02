import sys,re,json,csv,statistics as st,hashlib
from pathlib import Path as P
from collections import Counter
assert __debug__
p=P(sys.argv[1])
def rows(f):return list(map(json.loads,f.read_text().splitlines()))
def unit():
 log=(p/'segments.unitlog').read_text()
 assert 'status=0/SUCCESS' in log and '0 of 52' in log and re.search(r'^PDL [1-9]',log,re.M)
 for n in [8,16,24,32,64,96,128,320]:
  hits=re.findall(r'bench T='+str(n)+r' (\S+): ([\d.]+) us',log)
  assert [k for k,t in hits]==['dyn_conv2_add+wg_norm_pack','dyn_conv2_add_norm_pack','dyn_conv2_add_norm_pack','dyn_conv2_add+wg_norm_pack']*5
  ts=[float(t) for k,t in hits]
  a=[(ts[i]+ts[i+3])/2 for i in range(0,20,4)]
  b=[(ts[i+1]+ts[i+2])/2 for i in range(0,20,4)]
  print(n,'rows',round(st.median(a),3),round(st.median(b),3),round(100*st.median(1-y/x for x,y in zip(a,b)),2),'% saved',sum(x>y for x,y in zip(a,b)),'/5')
def replay():
 arms=['c4_'+k+'_4096' for k in ['trace_off','trace_on','clean_a','clean_b','clean_b2','clean_a2']]
 assert re.findall(r'^captured (\S+)',(p/'stdout').read_text(),re.M)==arms
 ref=rows(P('../S0.14/s014/data/c4_spec_a_4096.jsonl'))
 prof=[json.loads(l[8:]) for l in (p/'stderr').read_text().splitlines() if l.startswith('profile ')]
 assert len(prof)==12
 assert all((r['batch_slots'],r['max_context'],r['expert_slots'],r['kv'],r['arena_mib'],r['spec'])==(4,32768,10240,'nvfp4',2249,8) for r in prof)
 med=[]
 for i,leg in enumerate(arms):
  data=rows(p/(leg+'.jsonl'))
  assert len(data)==12
  for r,b in zip(data,ref):
   assert all(r[k]==b[k] for k in ('prompt','tokens','sha','i','finish','n'))
   assert r['n']==len(r['tokens'])==256
   assert hashlib.sha256(b''.join(bytes.fromhex(t[0]) for t in r['tokens'])).hexdigest()==r['sha']
  plan=(p/(leg+'.plan')).read_text()
  chunks=re.findall(r'T=(\d+) start=0 ring=33 src=1 all=(\d) map=2f2e7a964d6c6c5d missing=0',plan)
  assert Counter(int(t) for t,a in chunks)==Counter(r['prompt']-5 for r in data)
  assert all(int(a)==(int(t)>=4096) for t,a in chunks)
  log=(p/(leg+'.log')).read_text()
  if i<2:
   counts={};final=set()
   for tick,ba,fu,seg,hits in re.findall(r'SF17 (tick )?batch=(\d) fuse=(\d) seg=(\d+) N=2048 group=16 B=8 calls=(\d+)',(p/(leg+'.hits')).read_text()):
    key=(int(ba),int(fu),int(seg))
    assert key[1]==(i==1 and key[2] in ((1,2,3,4,8,12,16) if p.parent.name=="s017w" else (1,4,16)))
    counts[key]=max(int(hits),counts.get(key,0))
    if not tick:final.add(key)
   assert counts and (not i or any(k[1] for k in counts))
   if p.parent.name=='s017w':
    assert all(v%5==0 for v in counts.values())
    print('5-layer groups',sum(counts.values())//5,'fused',sum(n for k,n in counts.items() if k[1])//5)
   print(leg,'(batch,fused,segments)',counts,'complete' if set(counts)==final else 'lower bounds')
  else:assert 'SF17' not in plan+log
  pairs=[(int(n),float(t),int(a)) for n,t,a in re.findall(r'done\s+pp=(\d+)/0c\s+.*?tg=256 ([\d.]+)t/s acc=(\d+)%',log) if int(n)>4000]
  assert Counter(n for n,t,a in pairs)==Counter(r['prompt'] for r in data)
  m=st.median(t for n,t,a in pairs)
  print(leg,'median tok/s',round(m,3),'median accept %',st.median(a for n,t,a in pairs))
  med.append(m)
 drift=abs(med[2]-med[5])
 print('Clean control drift',round(drift,3),'reject' if drift>1.5 else 'within 1.5')
 samples=list(csv.reader((p/'telemetry.csv').open(),skipinitialspace=True))
 print('Telemetry',len(samples),'thermal slowdown samples',sum('Active' in r[6:8] for r in samples),'max sampled MiB',max(int(r[-1]) for r in samples))
 print('Replay PASS 18432 records')
unit()
if len(sys.argv)==2:
 assert json.loads((p/'result.json').read_text())['rc']==0
 assert rows(p/'restoration.jsonl')[-1]['verdict']=='RESTORED'
 replay()
