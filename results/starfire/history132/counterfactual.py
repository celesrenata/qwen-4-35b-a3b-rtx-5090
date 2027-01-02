"""Hold the query and every other score fixed. Recompute just the recent block."""
from report import *
a,b=[get_arm('refine_'+mode,Path('results.jsonl')) for mode in ['long','short']]
assert a['events'][-1]['query']==b['events'][-1]['query']
assert np.flatnonzero(a['sc'][-1]!=b['sc'][-1]).tolist()==[64543]
# All 127 nonnegative finite E4M3 values, nearest representable, even code on ties.
def e4(x):
    levels=np.array([(j/512 if j<8 else (1+(j%8)/8)*2**(j//8-7)) for j in range(127)],np.float32)
    d=np.abs(np.abs(x[:,None])-levels)
    match=d==d.min(axis=1,keepdims=True)
    index=np.where(match,np.arange(127)%2,2).argmin(axis=1)
    return np.copysign(levels[index],x)
y=a['focus'][-1]['keys'][1]
z=b['focus'][-1]['keys'][1]
print('Changed components',int((y!=z).sum()),'max abs',float(np.abs(y-z).max()),'E4M3 matches',int((e4(z)==y).sum()))
assert same(e4(z),y)
assert same(z,a['focus'][-1]['keys'][1])==False
old=np.load('evidence/refine_long.npz')
f=old['focus']
# After the original window commits, the long run also stores the same higher-precision key.
assert same(f[f['pos']==258183][-1]['keys'][1],z)
for src,dst in [(a,b),(b,a)]:
    alt=src['sc'][-1].copy()
    q=old['rows'][f['pos']==258179][-1,-512:].view('f4')
    alt[64543]=score(dst['focus'][-1]['keys'][1],q)
    assert same(alt,dst['sc'][-1])
    ids=np.sort(np.argsort(-alt,kind='stable')[:512])
    assert np.array_equal(ids,dst['sets'][1325])
    print('Recomputed',float(alt[64543]),'full score vector and top 512 identical to other history')
