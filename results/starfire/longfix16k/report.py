"""Recalculate selection overlap, accuracy and drift from saved compressed sets, scores and generations."""
import csv,json,math,lzma,statistics
from pathlib import Path
from grade import grade
assert __debug__
def get(path):return json.loads(Path(path).read_text())
def read(path):
    with open(path,newline='') as f:return list(csv.DictReader(f))
def sets(name):
    path=Path('sets')/name
    if path.with_suffix('.same').exists():
        name=path.with_suffix('.same').read_text().strip()
        assert name.endswith('-base')
        path=Path('sets')/name
    raw=lzma.decompress(path.with_suffix('.xz').read_bytes())
    keys=[(name,l,p) for name in prompts for p in [4095,8191,12287,*range(16368,16383+int(name.startswith('score')))] for l in range(10)]
    assert len(raw)==len(keys)*512
    out={}
    for i,k in enumerate(keys):
        bits=int.from_bytes(raw[i*512:(i+1)*512],'little')
        assert bits.bit_count()==512 and bits.bit_length()<=(k[2]+1)//4
        out[k]=bits
    return out
def compare(name):
    ref=sets(name.split('-')[0]+'-base')
    x=sets(name)
    actual={k:(v&ref[k]).bit_count() for k,v in x.items()}
    expected={(r['case'],int(r['layer']),int(r['position'])):int(r['common']) for r in read(name+'.csv')}
    assert actual==expected
    metrics=get(name+'.metrics.json')
    for group in ('score','fetch','code'):
        for layer in ('first','later','all'):
            a=[v for (n,l,p),v in actual.items() if n.startswith(group) and p>=16368 and (layer=='all' or (l==0)==(layer=='first'))]
            assert metrics[group+'-'+layer]==dict(overlap=statistics.mean(a)/512,count=len(a),exact=a.count(512))
    return [round(metrics['score-'+s]['overlap']*100,3) for s in ('first','later','all')]
def stats(path):
    r=read(path)
    assert len(r)==448
    for i,v in enumerate(r):
        assert v['fixture']==list(prompts)[i//64] and int(v['pos'])==16384+i%64
        assert int(v['target'])==prompts[v['fixture']][16385+i%64]
    def mean(key):return statistics.mean(float(x[key]) for x in r)
    return [sum(int(x['exact']) for x in r),sum(x['ref_top']==x['candidate_top'] for x in r),
            sum(x['candidate_top']==x['target'] for x in r),sum(x['candidate_top']=='248044' for x in r),
            round(mean('kl'),7),round(math.exp(mean('candidate_nll')),4),round(math.exp(mean('candidate_nll')-mean('ref_nll')),7)]
prompts=get('prompts.json')
print('arm first% later% all% exact top1 hits eot KL PPL ratio')
for f in sorted(Path('rows').glob('*.csv')):
    name=f.stem
    s=stats(f)
    metrics=get(name+'.metrics.json')
    assert s[:2]==[metrics['exact'],metrics['top1']] and s[-1]==round(metrics['ratio'],7) and s[4]==round(metrics['kl'],7)
    print(name,*compare(name),*s)
print('assistant arm exact top1 hits eot KL PPL ratio')
for f in sorted(Path('continuation/rows').glob('*.csv')):
    print(f.stem,*stats(f))
for suite in ['confirm','distributed']:
    print(suite,'arm retrieval labels coding same_output gains losses')
    for f in sorted(Path(suite).glob('*-*.json')):
        arm=f.stem
        base=get(f.parent/(arm.split('-')[0]+'-base.json'))
        result=get(f)
        scores=grade(result['outputs'],get(Path(suite)/'answers.json'))
        assert scores==result['grades'] and len(scores)==24
        print(arm,*[sum(s['pass'] for k,s in scores.items() if k.startswith('fetch')),sum(s.get('matches',0) for s in scores.values()),sum(s['pass'] for k,s in scores.items() if k.startswith('code')),
            sum(v==base['outputs'][k] for k,v in result['outputs'].items()),
            sum(v['pass'] and not base['grades'][k]['pass'] for k,v in scores.items()),
            sum(not v['pass'] and base['grades'][k]['pass'] for k,v in scores.items())])
