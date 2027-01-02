from common21 import *
from evidence import focus,needle
from os.path import commonprefix
for x in map(json.loads,gzip.open('C-inputs.gz')):
 b=x['body'];f=focus if 'tools' in b else needle
 a=encode(b);g=encode(f(b));k=len(commonprefix([a,g]))
 assert len(g)+12296<=262144
 print(x['id'],len(a),len(g),k,len(g)-k,x['tokens'],flush=True)
