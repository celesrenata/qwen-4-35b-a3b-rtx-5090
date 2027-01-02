from analyze import *
arms=['stock','s32','s33']
data={c:[read(f'{n}_{c}') for n in arms] for c in cs}
for c,sets in data.items():
 args=[json.loads(Path(f'{n}_{c}.args').read_text())[1:] for n in arms]
 assert args[0]==args[1]==args[2] and '10240' in args[0]
 for n,x in zip(arms,sets):
  assert 'zero-doorbell graph' in Path(f'{n}_{c}.log').read_text()
  assert len(x)==14 and all(len(r['ids'])==r['c']==c for r in x)
  assert all(r['k']==sizes[i//2] for i,r in enumerate(x))
  assert compare(sets[0],x)==0
for c,v in data.items():
 print('streams',c)
 for rep in [0,1]:
  rates=[speed(x[rep::2]) for x in v]
  print('wave',rep,*map(lambda x:round(x,2),rates), 'gain',gain(rates[0],rates[2]),gain(rates[1],rates[2]))
for i in [0,1]:
 counts=[0,0,0];spreads=[]
 for c,v in data.items():
  for j in range(0,14,2):
   counts[sum(v[-1][k]['tps']>v[i][k]['tps'] for k in [j,j+1])]+=1
   spreads.append(abs(gain(v[-1][j]['tps'],v[-1][j+1]['tps'])))
 print('vs',arms[i],'neither/one/both wins',counts,'s33 median abs wave difference %',round(st.median(spreads),2))
for i,arm in enumerate(arms):
 r=[z for c in cs for z in data[c][i]]
 print(arm,'wall',round(sum(x['wall'] for x in r),2),'waves',len(r),'IDs',sum(sum(map(len,x['ids'])) for x in r),'captures',sum(x['captures'] for x in r))

