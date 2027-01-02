"""Fixed independent prompt construction for the long-context generation screen."""
import json,random,sys,hashlib
from pathlib import Path
from tok import load
tok=load(sys.argv[1])
inputs=Path(sys.argv[2])/'inputs'
rng=random.Random(164027)
prompts={}
answers={}
def encode(s):return tok.encode(s)
for source in sorted(inputs.glob('*32K*.ids')):
    ids=list(map(int,source.read_text().strip().split(',')))
    prompts['score-'+source.stem]=ids[:16449]
for trial in range(9):
    depth=[.08,.50,.91][trial%3]
    for task in ['fetch','code']:
        name=f'{task}-{trial}'
        keys=rng.sample(range(10000,99999),18)
        # Put the three facts at separated depths. The final question shuffles their order.
        sites=[depth, [.50,.91,.08][trial%3],[.91,.08,.50][trial%3]]
        vals=rng.sample(range(100001,999999),3)
        if task=='fetch':
            head='Read the warehouse log. Look up the exact shipment codes requested at the end.\n'
            notes=[f'\nInventory note: shipment RD-{k} has bin label {v}.\n' for k,v in zip(keys,vals)]
            question='\nReturn only the three six-digit bin labels, separated by spaces, in this shipment order: '+', '.join(f'RD-{k}' for k in keys[:3])+'.'
            answers[name]=vals
        else:
            coeff=rng.sample(range(11,97),3)
            formula=['(x * factor + offset) % limit','((x + offset) * factor) % limit','(x * factor - offset) % limit'][trial//3]
            head='Read these configuration files. The final request names one target module. Ignore other modules.\n'
            notes=[f'\n# config/module_{keys[0]}.py\n{field} = {v}\n' for field,v in zip(['factor','offset','limit'],coeff)]
            question=f'\nFor module_{keys[0]} implement the formula {formula}. Substitute its three integer constants from the configuration. Return only Python code for def transform(x): with a single return expression using x, integer literals and arithmetic. No imports, comments or prose.'
            answers[name]=[trial//3,*coeff]
        filler=[]
        for j in range(1350):
            k=rng.randrange(10000,100000)
            if k in keys[:3]:continue
            if task=='fetch':
                filler.append(f'Inventory note: shipment RD-{k} has bin label {rng.randrange(100000,1000000)}.\n')
            else:
                filler.append(f'# config/module_{k}.py\nfactor = {rng.randrange(11,97)}\noffset = {rng.randrange(11,97)}\nlimit = {rng.randrange(11,97)}\n')
        body=encode(''.join(filler))
        intro=[248045,846,198]+encode(head)
        suffix=encode(question)+[248046,198,248045,74455,198,248068,271,248069,271]
        need=16384-len(intro)-len(suffix)-sum(len(encode(n)) for n in notes)
        body=body[:need]
        for where,note in sorted(zip(sites,notes),reverse=True):
            cut=int(need*where)
            while body[cut-1]!=198:cut-=1
            body[cut:cut]=encode(note)
        tokens=intro+body+suffix
        assert len(tokens)==16384
        for note in notes:assert note in tok.decode(tokens)
        prompts[name]=tokens
Path('prompts.json').write_text(json.dumps(prompts,separators=(',',':')))
Path('answers.json').write_text(json.dumps(answers))
print(len(prompts),{len(t) for t in prompts.values()})
