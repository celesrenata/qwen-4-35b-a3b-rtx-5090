from ground import ground
import sys,json,gzip,time,urllib.request,concurrent.futures,random
from pathlib import Path
def api(path,obj=None):
 data=None if obj is None else json.dumps(obj).encode()
 req=urllib.request.Request('http://127.0.0.1:18083/'+path,data,{'Content-Type':'application/json'})
 with urllib.request.urlopen(req,timeout=180) as f:return json.load(f)
def one(x):
 seed,i,b,arm=x
 if arm=='ground':b=ground(b)
 start=time.time()
 j=api('v1/chat/completions',dict(b,model='qwen4-35b-a3b'))
 c=j['choices'][0]
 return dict(id=i,arm=arm,seed=seed,finish_reason=c['finish_reason'],tool_calls=c['message'].get('tool_calls'),usage=j['usage'],start=start,end=time.time())
def main():
 seed,arm=sys.argv[1:3]
 assert seed in ('a','b') and arm in ('ground','base')
 out=Path(seed+'-'+arm+'.jsonl')
 done=set(json.loads(l)['id'] for l in out.read_text().splitlines()) if out.exists() else set()
 items=[(s,i,b,arm) for s,i,b in map(json.loads,gzip.open('inputs.gz')) if s==seed and i not in done]
 random.Random(1919).shuffle(items)
 with out.open('a') as f,concurrent.futures.ThreadPoolExecutor(6) as ex:
  for a in range(0,len(items),6):
   if Path('STOP').exists():return
   for retry in range(60):
    m=api('metrics');live=m['live']
    assert m['engine']['model']=='qwen4-35b-a3b' and m['engine']['batch_slots']==16
    if live['slots']['active']==0 and not live['queued']:break
    time.sleep(2)
   else:raise RuntimeError('busy')
   for r in ex.map(one,items[a:a+6]):
    print(json.dumps(r),file=f,flush=True)
   print(seed,arm,a+6,time.time(),flush=True)
if __name__=='__main__':main()
