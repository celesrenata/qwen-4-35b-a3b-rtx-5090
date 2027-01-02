"""Independent facts, complete records, disjoint identifiers, exact context length."""
import random,sys,json
from pathlib import Path
from tok import load
t=load(sys.argv[1])
out=Path(sys.argv[2])
rng=random.Random(246819)
prompts={}
answers={}
for i in range(12):
    for kind in ('fetch','code'):
        key=f'{kind}-{i}'
        keys=rng.sample(range(10000,100000),1800)
        labels=rng.sample(range(100000,1000000),1800)
        sites=[.06,.47,.93]
        rng.shuffle(sites)
        if kind=='code':
            formula=['(x * factor + offset) % limit','((x + offset) * factor) % limit','(x * factor - offset) % limit'][i%3]
            question=f'For module_{keys[0]} read the three separate settings and implement {formula}. Substitute its integer constants. Return only Python code for def transform(x): with a single arithmetic return expression. No imports, comments or prose.'
            values=rng.sample(range(11,98),3)
            fields=['factor','offset','limit']
            def setting(k,f,v):return f'config/module_{k}/{f}.py: {f} = {v}\n'
            targets=[setting(keys[0],f,v) for f,v in zip(fields,values)]
            distractors=[setting(k,f,rng.randrange(11,98)) for k in keys[1:540] for f in fields]
            rng.shuffle(distractors)
            answers[key]=[i%3,*values]
        else:
            question='For each shipment find its assigned bin, then look up that bin’s label. Return only the three six-digit labels separated by spaces in this shipment order: '+', '.join(f'RD-{k}' for k in keys[:3])+'.'
            def link(k,b):return f'Shipment RD-{k} uses bin B-{b}.\n'
            def label(b,v):return f'Bin B-{b} has label {v}.\n'
            targets=[link(k,b) for k,b in zip(keys[:3],keys[3:6])]+[label(k,v) for k,v in zip(keys[3:6],labels)]
            sites+=[.22,.65,.83]
            distractors=[r for k,b,v in zip(keys[6:800],keys[800:],labels[3:]) for r in [link(k,b),label(b,v)]]
            rng.shuffle(distractors)
            answers[key]=labels[:3]
        head=[248045,846,198]+t.encode('Read these records for the question at the end.\n')
        end=t.encode('\n'+question)+[248046,198,248045,74455,198,248068,271,248069,271]
        length=16384-len(head)-len(end)-sum(len(t.encode(n)) for n in targets)
        rows=[]
        for row in distractors:
            ids=t.encode(row)
            if len(rows)+len(ids)>length:break
            rows+=ids
        rows+=[198]*(length-len(rows))
        for where,note in sorted(zip(sites,targets),reverse=True):
            p=int(where*length)
            while rows[p-1]!=198:p-=1
            rows[p:p]=t.encode(note)
        text=t.decode(rows)
        assert all(text.count(n)==1 for n in targets)
        prompts[key]=head+rows+end
        assert len(prompts[key])==16384
d=Path('distributed')
(d/'answers.json').write_text(json.dumps(answers))
s=json.dumps(prompts,separators=(',',':'))
(d/'prompts.json').write_text(s)
(out/'distributed.json').write_text(s)
probe=Path('confirm/probe2.py').read_text().replace('clean.json','distributed.json')
(d/'probe4.py').write_text(probe)
(out/'probe4.py').write_text(probe)
run=Path('confirm/run2.sh').read_text().split('done\ntimeout')[0]+'done\necho pass > "$GPUQ_JOB_DIR/verdict"\n'
run=run.replace(' shared-bf16','').replace(' nv-packed;',';').replace('probe2.py','probe4.py').replace('lock2','lock4')
(d/'run4.sh').write_text(run)
(out/'run4.sh').write_text(run)
