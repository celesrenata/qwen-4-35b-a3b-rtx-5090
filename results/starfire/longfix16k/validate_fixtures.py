"""Audit decoded tasks independently of generator metadata. Requires the original tokenizer."""
from tok import load
from pathlib import Path
import json,re,sys
t=load(sys.argv[1])
for suite in ('confirm','distributed'):
    prompts=json.loads((Path(suite)/'prompts.json').read_text())
    answers=json.loads((Path(suite)/'answers.json').read_text())
    for name,ids in prompts.items():
        text=t.decode(ids)
        a=answers[name]
        if name.startswith('fetch'):
            keys=re.findall(r'RD-(\d+)',text.split('order: ')[-1])
            assert len(keys)==3
            for k,value in zip(keys,a):
                if suite=='distributed':
                    b,=re.findall(r'Shipment RD-'+k+r' uses bin B-(\d+)\.',text)
                    v,=re.findall(r'Bin B-'+b+r' has label (\d+)\.',text)
                else:
                    v,=re.findall(r'Shipment RD-'+k+r': label (\d+)',text)
                assert int(v)==value
        else:
            key=re.findall(r'module_(\d+)',text)[-1]
            if suite=='distributed':
                values=[]
                for f in ['factor','offset','limit']:
                    v,=re.findall('config/module_'+key+'/'+f+r'\.py: '+f+r' = (\d+)',text)
                    values.append(v)
            else:
                values,=re.findall('module_'+key+r': factor=(\d+), offset=(\d+), limit=(\d+)',text)
            assert list(map(int,values))==a[1:]
            assert ['(x * factor + offset) % limit','((x + offset) * factor) % limit','(x * factor - offset) % limit'][a[0]] in text
    print(suite,len(prompts),'prompt answers uniquely recoverable')
