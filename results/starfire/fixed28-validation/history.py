"""Compare emitted tokens across histories, arms and the previous trace-enabled builds."""
from metrics import *
def check(path):
    rows=read(path)
    prev=read(Path('../history132/fix/results.jsonl'))
    meta=json.load(open('../continuations1024/manifest.json'))
    labels=meta['labels']
    index={(r['label'].split('-')[1],r['idx']):r['tokens'] for r in rows}
    prior={(r['label'].split('-')[1],r['idx']):r['tokens'] for r in prev}
    out={}
    for (tag,i),t in index.items():
        mode=tag.split('_')[1]
        name=labels[i]
        if i<4:assert t==prior[('exact' if tag.startswith('fp32') else 'packed')+'_'+mode,i],(tag,name)
        if not tag.startswith('fixed'):continue
        if ('fp32_'+mode,i) not in index:continue
        a=index['fp32_'+mode,i]
        entry=out[tag+'-'+name]=diff(a,t)
        if i>=4:
            ref=meta['targets'][name]['reference']
            entry['source_prefix']=[next((j for j,(x,y) in enumerate(zip(r,ref)) if x!=y),min(len(r),len(ref))) for r in (a,t)]
        print(tag,name,len(a),len(t),entry['first'],entry['equal'],entry.get('source_prefix',''))
    for arm in ('fixed','fp32'):
        for i in range(3,8):
            if (arm+'_short',i) not in index or (arm+'_long',i) not in index:continue
            r=out[arm+'-history-'+labels[i]]=diff(index[arm+'_long',i],index[arm+'_short',i])
            print(arm,'history',labels[i],r['first'],r['equal'])
    if len(rows)==32:Path('history.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':check(Path(sys.argv[1]) if len(sys.argv)>1 else Path('raw/long/results.jsonl'))
