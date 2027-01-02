from common import *
import re,random
sys.path.insert(0,str(T/'leviathan'))
import lv05_ctxprobe as lv
def answers(body):
 # Independent scoring only. The serving process never sees these labels.
 text=body['messages'][0]['content']
 names=text.split('these projects: ')[-1].split('.')[0].split(', ')
 assert len(names)==3
 slots=[]
 for name in names:
  matches=re.findall(r'(?i)(?<![a-z0-9])'+re.escape(name)+r'(?:_ACCESS_CODE\s*=\s*"| access code:\s*| is )([A-Z]{2}[0-9]{5})\b',text)
  assert len(set(matches))==1,(name,matches)
  slots.append(dict(name=name,code=matches[0],decoys=[]))
 return slots
def evaluate(out,label,body,slots):
 start=time.monotonic();r=chat(body);msg=r['choices'][0]['message'];answer=msg.get('content') or ''
 grades=lv.grade(answer,slots)
 result=dict(label=label,seconds=round(time.monotonic()-start,2),prompt=r['usage']['prompt_tokens'],output=r['usage']['completion_tokens'],request=hashlib.sha256(json.dumps(body,sort_keys=True).encode()).hexdigest(),answer=answer[:800],correct=sum(x['ok'] for x in grades),count=len(slots),slots=grades)
 with open(out/'trials.jsonl','a') as f:print(json.dumps(result),file=f)
 print(label,result['correct'],len(slots),result['prompt'],result['seconds'],flush=True)
 return result
def screen(out,engine,holdout=False):
 rows=[]
 with server(out,engine):
  if not holdout:
   for r in corpus():
    if r['test']=='needle':
     b=dict(r['body'],stream=False);rows.append(evaluate(out,r['id'],b,answers(b)))
  for ctx in [32768,131072,262144]:
   target={32768:25500,131072:123500,262144:250000}[ctx]
   for i in range(6 if holdout else 3):
    seed=(842139 if holdout else 634180)+i
    n=target//32
    for _ in range(5):
     text,slots=lv.build(n,seed,ctx,6 if holdout else 4)
     if holdout:
      # Fresh identifiers test boundaries and near-name distractors outside the historical names.
      aliases={nm: 'x'+str(seed%113)+nm for z in slots for nm in [z['name']]+[d['name'] for d in z['decoys']]}
      text=re.sub(r'(?i)(?<![a-z0-9])(?:'+'|'.join(map(re.escape,aliases))+r')(?![a-z0-9])',lambda m:aliases[m[0].lower()],text)
      for z in slots:
       for obj in [z]+z['decoys']:obj['name']=aliases[obj['name']]
     b=dict(messages=[dict(role='user',content=text)],reasoning_effort='low',temperature=0,max_tokens=4096,stream=False)
     count=req('/v1/messages/count_tokens',dict(messages=b['messages'],model='x',max_tokens=1))['input_tokens']
     if abs(count-target)<target*.01:break
     n=max(10,round(n*target/count))
    assert count+5000<=ctx and count>.94*target,(ctx,count)
    rows.append(evaluate(out,f'fresh-{ctx}-{seed}',b,slots))
 summary=dict(tasks=len(rows),perfect=sum(r['correct']==r['count'] for r in rows),correct=sum(r['correct'] for r in rows),slots=sum(r['count'] for r in rows),historical=sum(r['correct']==r['count'] for r in rows if r['label'].startswith('needle')),indexed=(out/'server.out').read_text(errors='ignore').count('[recall]'))
 write(out/'result.json',summary);print(summary)
if __name__=='__main__':
 if len(sys.argv)==1:
  for r in corpus():
   if r['test']=='needle':print(r['id'],len(answers(r['body'])))
 else:screen(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]=='holdout')
