"""Separate format generalization check. The request has no answer key."""
from common import *
from needles import lv,evaluate
import random
def make(n,seed):
 rng=random.Random(seed)
 keys=['svc'+rng.randbytes(4).hex() for _ in range(3)]
 inserts=[];slots=[]
 for k,pos in zip(keys,[.074,.49,.94]):
  code=lv.code(rng); decoys=[]
  for j in range(5):
   name=k if not j else k[:-1]+str(j)+'z'
   value=code if not j else lv.near_code(rng,code)
   if j:decoys.append(dict(name=name,code=value))
   inserts.append((round(n*(pos+rng.uniform(-.035,.035))),f'On Friday the operator wrote {value} on the release ticket for {name}.'))
  slots.append(dict(name=k,code=code,decoys=decoys,pos=pos))
 lines=[lv.filler_line(rng,i,'log') for i in range(n)]
 for i,s in sorted(inserts,reverse=True):lines.insert(i,s)
 lines+=['','Which ticket values did the operator record for '+', '.join(keys)+'? Use one line per service, in the format service: VALUE. Return those lines only.']
 return '\n'.join(lines),slots
def main(out,engine,mega):
 rows=[]
 with server(out,engine,mega=mega,res=int(sys.argv[4])):
  for target in ([512000,1000000] if mega else [25500,123500,250000]):
   for i in range(3):
    seed=578221+target+i;n=target//32
    for _ in range(6):
     text,slots=make(n,seed)
     body=dict(messages=[dict(role='user',content=text)],reasoning_effort='low',temperature=0,max_tokens=4096,stream=False)
     count=req('/v1/messages/count_tokens',dict(messages=body['messages'],model='x',max_tokens=1))['input_tokens']
     if abs(count-target)<target*.009:break
     n=round(n*target/count)
    assert abs(count-target)<target*.02 and count+5000<shape(mega)[0]
    rows.append(evaluate(out,f'ticket-{target}-{seed}',body,slots))
 write(out/'result.json',dict(tasks=len(rows),correct=sum(r['correct'] for r in rows),slots=3*len(rows),indexed=(out/'server.out').read_text(errors='ignore').count('[recall]')))
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]=='large')
