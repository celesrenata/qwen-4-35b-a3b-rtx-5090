import json,sys
from pathlib import Path
sys.path.insert(0,str(Path('../../../port/tools').resolve()))
from model_file import ModelFile
from tokenizer import Tokenizer
mf=ModelFile(sys.argv[1])
def read(name):return mf.read('tokenizer/'+name)
v=json.loads(read('vocab.json'))
tokens=[None]*len(v)
for t,i in v.items():tokens[i]=t
tok=Tokenizer(tokens,read('merges.txt').decode().replace('\r\n','\n').split('\n'),json.loads(read('token_type.json')),pre=json.loads(read('tokenizer.json')).get('pre','qwen35'))
problems=[
'Write a Python function to merge overlapping half-open ranges. Include type annotations, a docstring, and eight unit tests covering empty, adjacent, nested and disjoint ranges.',
'Implement a bounded LRU cache in TypeScript with get and set. Include tests for eviction, update, and zero capacity.',
'Write a Rust streaming CSV field parser supporting escaped quotes. Include unit tests for embedded newlines and malformed input.',
'Implement a Go worker pool with cancellation, bounded parallelism and tests for error propagation.'
]
cases={}
for i in range(16):
    name=['cpu','latency','memory','requests','disk','network','threads','time','bandwidth','usage','retries','pressure','rate','idle','temperature','load'][i]
    sample='\n'.join(f'    {name}_{j:02}: int = {j}' for j in range(32))
    for kind,question in [('repeat',f'Return exactly the following Python dataclass twice. Rename only the class to SnapshotA then SnapshotB. Preserve all fields and defaults.\n@dataclass\nclass Original:\n{sample}'),
        ('edit',f'Return the 6 fields of this class unchanged, including the decorator and class header. Then add a method that validates all 6 fields, raises ValueError for negatives, and computes their mean. Include tests.\n@dataclass\nclass Original:\n{chr(10).join(sample.splitlines()[:6])}'),
        ('code',problems[i%4]+f' Use the identifier {name} in the example.')]:
        msg=question+'\nOutput code only.'
        ids=[248045,846,198]+tok.encode(msg)+[248046,198,248045,74455,198,248068,271,248069,271]
        cases[kind+str(i)]=ids
        if i==0: print(tok.decode(ids)[:135],tok.decode(ids)[-60:])
Path('inputs.json').write_text(json.dumps(cases))
