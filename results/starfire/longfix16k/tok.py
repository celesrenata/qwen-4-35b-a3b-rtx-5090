import json,sys
from model_file import ModelFile
from tokenizer import Tokenizer
def load(path):
    m=ModelFile(path)
    def get(name):return m.read('tokenizer/'+name)
    vocab=json.loads(get('vocab.json'))
    tokens=[None]*len(vocab)
    for t,i in vocab.items(): tokens[i]=t
    return Tokenizer(tokens,get('merges.txt').decode().splitlines(),json.loads(get('token_type.json')),pre=json.loads(get('tokenizer.json')).get('pre','qwen35'))
if __name__=='__main__':
    t=load(sys.argv[1])
    print(t.decode([248045,846,198,248046,198,248045,74455,198,248068,271,248069,271]))
    print(t.encode('def foo(x):\n    return x * 2'))
