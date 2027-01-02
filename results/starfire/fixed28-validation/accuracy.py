from pathlib import Path
import sys,math,csv,json,lzma
from statistics import mean
assert __debug__
def load(path):return json.loads(Path(path).read_text())
sys.path.insert(0,'../longfix16k')
from grade import grade
def score(name):
    rows=list(csv.DictReader(open(name+'.csv')))
    assert len(rows)==448 and [int(x['pos']) for x in rows]==list(range(16384,16448))*7
    h=load(name+'-hashes.json')
    exact=sum(int(x['exact']) for x in rows)
    assert (h['fp32']==h['fixed'])==(exact==448)
    ppl=[math.exp(mean(float(x[k+'_nll']) for x in rows)) for k in ['fp32','fixed']]
    return dict(exact=exact,top1=sum(x['fp32_top']==x['fixed_top'] for x in rows),mean_kl=mean(float(x['kl']) for x in rows),max_abs=max(float(x['max_abs']) for x in rows),ppl=ppl,ratio=ppl[1]/ppl[0],first_changed=next(([x['case'],x['step']] for x in rows if x['exact']=='0'),None))
def selection():
    with lzma.open('raw/sampled.json.xz','rt') as f:r=json.load(f)
    matches=[];changed=[]
    assert len(r['fp32'])==len(r['fixed'])==25
    for a,b in zip(r['fp32'],r['fixed']):
        assert a['case']==b['case'] and a['blocks'].keys()==b['blocks'].keys()
        for k,g in a['blocks'].items():
            h=b['blocks'][k]
            assert len(g)==len(h)==len(set(g))==len(set(h))==512
            matches.append(len(set(g)&set(h)))
        if not a['case'].startswith('score-') and a['tokens']!=b['tokens']:changed.append(a['case'])
    assert len(matches)==4570
    return dict(exact=matches.count(512),total=len(matches),min_overlap=min(matches),screen_changed=changed)
def tasks(name):
    r=load(name+'.json')
    answers=load('../longfix16k/'+('confirm' if name=='clean' else name)+'/answers.json')
    out={}
    for arm,v in r.items():
        g=v['grades']
        assert g==grade(v['text'],answers) and len(g)==24
        out[arm]=dict(retrieval=sum(x['pass'] for k,x in g.items() if k.startswith('fetch')),labels=sum(x.get('matches',0) for x in g.values()),code=sum(x['pass'] for k,x in g.items() if k.startswith('code')),failures=[k for k,x in g.items() if not x['pass']])
    out['changed_tokens']=[k for k in answers if r['fp32']['tokens'][k]!=r['fixed']['tokens'][k]]
    out['changed_grades']=[k for k in answers if r['fp32']['grades'][k]!=r['fixed']['grades'][k]]
    return out
if __name__=='__main__':
    summary={k:score(k) for k in ['original','continuation']}
    summary['prefill']=selection()
    summary.update({k:tasks(k) for k in ['clean','distributed']})
    print(json.dumps(summary,indent=2))
