from compare import ref,read
import statistics as st,collections
def stat(r):
 return round(sum(x['n'] for x in r)*1000/sum(x['ms'] for x in r),2)
for n in range(2,9):
 try:
  k='cap'+str(n)
  rows=read(k)
  widths=[int(l.split()[1]) for l in open(k+'.windows') if l.startswith('W ')]
  assert max(widths)==n and len(rows)==28
 except (OSError,AssertionError):continue
 print(n,stat(rows),stat([x for x in rows if x['j']<16]),stat([x for x in rows if x['j']>=16]),sum(x['ids']!=ref[x['j']] for x in rows),len(widths),round(st.mean(widths),2),dict(sorted(collections.Counter(widths).items())))
