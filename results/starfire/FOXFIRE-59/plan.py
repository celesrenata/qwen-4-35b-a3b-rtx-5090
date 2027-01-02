import json
def make():
 for effort in ('low','off','high','xhigh'):
  for k in (4,64,256):
   for w in (16,8,4,1):
    for kind in (['mixed'] if w>1 else ['json','tool']):
     ids=list(range(w)) if w>1 else [int(kind=='tool')]
     order='BC' if (k+w)%3 else 'CB'
     if w==16:
      order='P'+('ABCCBCBBC' if k==256 and effort=='low' else 'BCCB')
     for i,a in enumerate(order):
      yield [f'{a}-{effort}-{k}-{w}-{kind}-{i}',[f'{k}-16-{j}' for j in ids]]
   if k==256 and effort=='low':
    for i,a in enumerate('PACCABBC'):
     yield [f'{a}-low-256-16-tools-{i}',[('all-' if j%2==0 else '')+f'256-16-{j}' for j in range(16)]]
if __name__=='__main__':
 v=list(make());json.dump(v,open('plan.json','w'));print(len(v),sum(len(ids) for _,ids in v))
