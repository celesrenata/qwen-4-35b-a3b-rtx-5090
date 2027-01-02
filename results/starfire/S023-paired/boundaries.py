from common21 import *
from evidence import focus
turn,user,assistant=[tok.encode(s,parse_special=True)[0] for s in ('<|im_start|>','user','assistant')]
print('turn/user/assistant',turn,user,assistant,flush=True)
def pos(tokens):
 at=max(i for i,x in enumerate(tokens) if x==turn)
 assert tokens[at+1]==assistant
 prev=max(i for i in range(at) if tokens[i]==turn)
 return at,prev if tokens[prev+1]==user else at
for row in map(json.loads,gzip.open('../S0.21/C-inputs.gz')):
 b=row['body']
 if not b.get('tools'):continue
 x=encode(b);y=encode(focus(b))
 a,p=pos(x);c,q=pos(y)
 same=p==q and x[:p]==y[:q]
 print(row['id'],len(x),len(y),a,c,p,q,int(same),int(x[:a]==y[:a]),flush=True)
