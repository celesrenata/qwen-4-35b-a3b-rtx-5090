"""Check the first-selection intervention, uninstrumented replay and previous-request control."""
from compare import *
base=list(map(json.loads,open('results.jsonl')))
part=len(sys.argv)>1
logs=list(map(json.loads,open(sys.argv[1] if part else 'intervention/results.jsonl')))
assert all(r['cmd'][1:]==base[0]['cmd'][1:] and r['cap']==262144 and r['n']==len(data[r['idx']]) for r in logs)
assert part or len(logs)==20
def tokens(logs,arm,i):
    a,=[r for r in logs if r['idx']==i and r['label'].endswith('-'+arm)]
    return a['tokens']
def case(arm,i,extra=False):
    v=np.load(('intervention/' if extra else '')+f'evidence/{arm}-{i}.npz')
    t=tokens(logs if extra else base,arm,i)
    assert list(v['inputs'])==[data[i][-1]]+t[:-1]
    assert v['sets'].shape==(10*len(t),512)
    return v['sets'],t,v['query']
out={}
for i in range(2,8):
    if part and not Path(f'intervention/evidence/refine-{i}.npz').exists():continue
    key=meta['labels'][i]
    n=len(data[i])
    a=case('protected',i)
    b=case('refine',i)
    c=case('refine',i,True)
    before=compare(a,b,n)
    after=compare(a,c,n)
    change=before['first_selection']
    idx=10*change['step']+change['layer']//4
    applied=bool(np.array_equal(c[0][:idx+1],a[0][:idx+1]) and np.array_equal(c[2][:idx+1],a[2][:idx+1]))
    info=dict(before=before,after=after,restored_through_first=applied,intervention_length=len(c[1]))
    if not part or any(r['idx']==i and r['label'].endswith('-plain') for r in logs):
        t=tokens(logs,'plain',i)
        info['untraced_first_difference_vs_traced']=first(t,b[1])
        info['untraced_first_difference_vs_controls']=first(t,a[1])
    out[key]=info
    print(key,'applied',applied,'before',before['first_token'],'after',after['first_token'],'first selection now',after['first_selection'],'untraced vs traced',info.get('untraced_first_difference_vs_traced','pending'))
if not part:
    a=case('protected',3)
    b=case('refine',3)
    c=case('history',3,True)
    assert tokens(logs,'history',2)==tokens(base,'refine',2)[:256]
    n=len(data[3])
    out['short_history']=dict(vs_protected=compare(a,c,n),vs_long_history=compare(b,c,n),
        prior_tokens=c[1][:256]==old[str(n)]['tokens']['refine'],
        prior_sets=np.array_equal(c[0][:2560],oldsets[str(n)+'_refine_sets']))
    print('history',out['short_history'])
    Path('intervention/report.json').write_text(json.dumps(out,indent=2)+'\n')
