from analyze import *
d={(k,c):v for k in sizes for c in streams if (v:=get(k,c))}
for j in (0,1,2):
 for selector in (streams,streams[1:]):
  armsrows=[[v[a][j] for (k,c),v in d.items() if c in selector] for a in range(2)]
  x,y=armsrows
  print(labels[j],len(x),'faster',sum(b['tps']>a['tps'] for a,b in zip(x,y)),'delta',round(compare(pool(x),pool(y)),2))
  for ar,rows in zip(arms,armsrows):
   print(ar,'tps %.2f'%pool(rows),'sec,wall,load,total,batch,captures',*[round(sum(r[f] for r in rows),3) for f in ('sec','wall','load','total','batch','captures')])
for a in range(2):
 rows=[r for t in d.values() for r in t[a]]
 print(arms[a],'all',round(pool(rows),2),round(sum(r['total'] for r in rows),2),sum(r['batch'] for r in rows),sum(r['captures'] for r in rows))
for k in sizes:
 if (k,16) in d:
  print(k,*[(round(a[0]['total'],2),round(a[0]['wall'],2),a[0]['batch'],a[2]['batch']) for a in d[k,16]])

