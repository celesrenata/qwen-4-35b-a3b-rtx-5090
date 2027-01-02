"""Clean-room tasks. Never split a record or reuse a module ID."""
import json,sys,random
from pathlib import Path
from tok import load
t=load(sys.argv[1])
rng=random.Random(852990)
inputs={}
answers={}
for i in range(12):
    for kind in ('fetch','code'):
        name=f'{kind}-{i}'
        keys=rng.sample(range(10000,100000),1500)
        numbers=rng.sample(range(100000,1000000),1500)
        sites=[.05,.48,.94]
        rng.shuffle(sites)
        if kind=='code':
            form=['(x * factor + offset) % limit','((x + offset) * factor) % limit','(x * factor - offset) % limit'][i%3]
            a,b,c=rng.sample(range(11,98),3)
            question=f'Implement {form} for module_{keys[0]} using its integer constants. Return only Python code for def transform(x): with one return statement using arithmetic, x and integer literals. No imports, comments or prose.'
            def record(k,a,b,c):return f'module_{k}: factor={a}, offset={b}, limit={c}\n'
            notes=[(sites[0],record(keys[0],a,b,c))]
            body=[record(k,*rng.sample(range(11,98),3)) for k in keys[3:]]
            answers[name]=[i%3,a,b,c]
        else:
            def record(k,v):return f'Shipment RD-{k}: label {v}\n'
            question='Return only the three six-digit labels separated by spaces in this order: '+', '.join(f'RD-{k}' for k in keys[:3])+'.'
            notes=[(d,record(k,v)) for d,k,v in zip(sites,keys,numbers)]
            body=[record(k,v) for k,v in zip(keys[3:],numbers[3:])]
            answers[name]=numbers[:3]
        head=[248045,846,198]+t.encode('Consult the following records for the request at the end.\n')
        end=t.encode('\n'+question)+[248046,198,248045,74455,198,248068,271,248069,271]
        size=16384-len(head)-len(end)
        rows=[]
        for row in body:
            tokens=t.encode(row)
            if len(rows)+len(tokens)+sum(len(t.encode(n)) for d,n in notes)>size:break
            rows.extend(tokens)
        for d,n in sorted(notes,reverse=True):
            p=int(d*size)
            while rows[p-1]!=198:p-=1
            rows[p:p]=t.encode(n)
        text=t.decode(rows)
        for j,(_,n) in enumerate(notes):
            assert text.count(n)==1 and text.count(('module_' if kind=='code' else 'RD-')+str(keys[j]))==1
        ids=head+rows+[198]*(size-len(rows))+end
        assert len(ids)==16384
        inputs[name]=ids
Path('prompts.json').write_text(json.dumps(inputs,separators=(',',':')))
Path('answers.json').write_text(json.dumps(answers))
