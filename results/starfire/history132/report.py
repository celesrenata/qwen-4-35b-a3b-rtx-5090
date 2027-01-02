from replay import *
import itertools
def load(f):return json.loads(Path(f).read_text())
def same(a,b):return np.array_equal(a.view('u4'),b.view('u4'))
def first(a,b):return next((i for i,(x,y) in enumerate(zip(a,b)) if x!=y),None if len(a)==len(b) else min(len(a),len(b)))
def sha(a):return hashlib.sha256(a.tobytes()).hexdigest()
def get_arm(a,root):
    log=[json.loads(line) for line in root.read_text().splitlines() if line.endswith('}')]
    items=[r for r in log if r['label'].endswith('-'+a)]
    assert [r['n'] for r in items]==[4096,32768,131072,258048]
    assert [len(r['tokens']) for r in items[:3]]==[64,256,256 if a.endswith('short') else 1024]
    t=items[-1]['tokens']
    p=Path('evidence')/a
    r=np.load(str(p)+'-3.npz')
    sets=r['sets'];q=r['query']
    assert len(t)*10==len(sets)==len(q) and list(r['inputs'][1:])==t[:-1]
    m=np.load(str(p)+'.npz')
    z=m['focus'];mask=z['pos']==258179
    rows=m['rows'][mask];focus=z[mask]
    sc=m['scores']
    assert np.array_equal(sc[:,[1895,64543]],focus['pair'])
    assert len(focus)==len(rows) and focus[-1]['token']==t[131]
    assert sha(rows[-1,-512:])==q[1325].tobytes().hex()
    assert np.array_equal(sets[1325],np.sort(rows[-1,8:2056].reshape(512,4)[:,0]//4))
    events=[]
    for row,x,s in zip(rows,focus,sc):
        query=row[-512:].view('<f4')
        pair=x['pair']
        calc=np.array([score(k,query) for k in x['keys']])
        events.append(dict(row=int(x['row']),token=int(x['token']),query=sha(query),key_hashes=[sha(k) for k in x['keys']],scores=pair.tolist(),
            replay=calc.tolist(),ranks=[1+int((s>v).sum()) for v in pair],ties=[int((s==v).sum()) for v in pair],selected=[b*4 in row[8:2056] for b in (1895,64543)]))
    return dict(t=t,q=q,sets=sets,focus=focus,sc=sc,events=events,windows=load(str(p)+'.json'),prior=items[2]['tokens'],cmd=items[-1]['cmd'][1:])
def compare(a,b):
    assert a['cmd']==b['cmd']
    u,v=a['t'],b['t']
    j=first(u,v)
    lim=10*min(len(u),len(v),len(u) if j==None else j+1)
    x,y=a['sets'][:lim],b['sets'][:lim]
    d=np.flatnonzero((x!=y).any(1))
    event=None
    if len(d):
        k=int(d[0])
        event=dict(step=k//10,layer=k%10*4+3,same_query=bool(a['q'][k]==b['q'][k]),out=sorted(map(int,set(x[k])-set(y[k]))),into=sorted(map(int,set(y[k])-set(x[k]))))
    return dict(first_token=j,same_positions=sum(p==q for p,q in zip(u,v)),lengths=[len(u),len(v)],compared=lim,changed=len(d),first_selection=event,
       identical_queries=int((a['q'][:lim]==b['q'][:lim]).sum()),first_different_window=first(a['windows'],b['windows']),
       step132_scores_changed=int((a['sc'][-1]!=b['sc'][-1]).sum()),step132_same_query=a['events'][-1]['query']==b['events'][-1]['query'],
       step132_key_components_changed=(a['focus'][-1]['keys']!=b['focus'][-1]['keys']).sum(axis=1).tolist())
def main():
    partial=len(sys.argv)>1
    methods=['refine','protected','p28','uniform','reset','exact','packed']
    cases={}
    out={'attempts':{},'pairs':{}}
    for method in methods:
        for mode in ('long','short'):
            a=method+'_'+mode
            if partial and not Path('evidence/'+a+'-3.npz').exists():continue
            root=Path('results.jsonl') if method in methods[:3] else Path(sys.argv[1]) if partial else Path('fix/results.jsonl')
            r=cases[a]=get_arm(a,root)
            out['attempts'][a]=r['events']
    for a,b in itertools.combinations(cases,2):
        if a.split('_')[0]!=b.split('_')[0] and a.split('_')[1]!=b.split('_')[1]:continue
        d=compare(cases[a],cases[b])
        out['pairs'][a+'-'+b]=d
        if a.endswith('long') and b.endswith('short') or a.startswith('protected_'):
            print(a,b,'same',d['same_positions'],'first',d['first_token'],'sets',d['changed'],'first',d['first_selection'] and d['first_selection']['step'],'window',d['first_different_window'])
    if not partial:Path('report.json').write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':main()
