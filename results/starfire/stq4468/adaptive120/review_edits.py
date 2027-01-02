"""Offline check for the transition from copied fields to a method, without executing model output."""
import sys,json,re
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[1]).resolve()/'tools'))
from model_file import ModelFile
from tokenizer import Tokenizer
mf=ModelFile(sys.argv[2])
def read(key):
    return mf.read('tokenizer/'+key)
v=json.loads(read('vocab.json'))
tokens=[None]*len(v)
for name,index in v.items():tokens[index]=name
tok=Tokenizer(tokens,read('merges.txt').decode().replace('\r\n','\n').split('\n'),
              json.loads(read('token_type.json')),pre=json.loads(read('tokenizer.json')).get('pre','qwen35'))
for run in map(Path,sys.argv[3:]):
    found=0
    distinct={}
    for f in sorted(run.glob('*-adaptive/results.jsonl')):
        for r in map(json.loads,f.open()):
            if r['trial']<0:continue
            for key,t in zip(r['keys'],r['tokens']):
                if key.startswith('edit'):
                    distinct.setdefault(tuple(t),key)
    for t,key in distinct.items():
        text=tok.decode(list(t))
        method=re.search(r'\bdef\s+\w+\(',text)
        fields=re.findall(r'\w+_\d+: int = \d+',text[:method.start() if method else len(text)])
        found+=bool(method and len(fields)>=6)
    print(run.name,len(distinct),'distinct edit completions,',found,'with six or more fields followed by a function')
