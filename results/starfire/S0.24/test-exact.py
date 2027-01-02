import sys,os,time,threading,json,gzip,re,subprocess as sp,urllib.request,hashlib,collections
from pathlib import Path
sys.path[:0]=['../S0.21','../S0.22-replay','../S0.20']
from evidence import focus
from policy import flag
mode=sys.argv[1]
port=18083 if mode=='control' else 18084
expected=-1 if mode=='control' else 846
service='foxfire-qwen4' if mode=='control' else 'sf24-exact'
def api(path,b=None,sid=None):
 h={'Content-Type':'application/json'}
 if sid:h.update({'X-Session-Id':sid,'X-Session-Conversations':'1'})
 req=urllib.request.Request(f'http://127.0.0.1:{port}/'+path,None if b is None else json.dumps(b).encode(),h)
 with urllib.request.urlopen(req,timeout=120 if b else 5) as f:return json.load(f)
def cmd(*a):return sp.check_output(a,text=True,timeout=5).strip()
def unit(name,p):return cmd('systemctl','show',name,'-p',p,'--value')
def state():
 m=api('metrics');e=m['engine'];v=m['live']
 assert (e['model'],e['batch_slots'],e['context'],e['kv'],e['spec'],e['tail_role_token'],e['expert_slots'])==('qwen4-35b-a3b',16,262144,'nvfp4',8,expected,10240)
 return [v['slots']['active'],v['queued'],e['kv_host_mib']]
def inputs(tag):
 yield from map(json.loads,gzip.open('../S0.21/'+tag+'-inputs.gz'))
def risk(b,r):return flag(b,r) in ('original','overflow','multiple')
def guard():
 try:
  while True:
   k=cmd('journalctl','-k','-b','--since','@'+str(t0),'--no-pager','-o','cat')
   assert not re.search('Xid|dmaAllocMapping|NV_ERR_NO_MEMORY|mapping multiple BARs|GPU is probably locked',k,re.I),k[-350:]
   assert unit(service,'MainPID')==pid and unit('foxfire-front','ActiveState')=='inactive'
   q=cmd('nvidia-smi','-q','-d','MEMORY')
   free,bar=map(int,re.findall(r'Free\s+: (\d+) MiB',q)[:2])
   print(time.time(),free,bar,*state(),file=monitor,flush=True)
   assert free>256 and bar>8 and not Path('STOP').exists()
   ready.set();time.sleep(1)
 except BaseException as e:
  import traceback;traceback.print_exc();print('HALT',repr(e),flush=True);os._exit(42)
def screen():
 counts=collections.Counter()
 for s,i,b in map(json.loads,gzip.open('../S0.19/inputs.gz')):
  if s!='a' or focus(b)==b:continue
  kind='128' if '-128-' in i else '32'
  if counts[kind]>=(2 if kind=='128' else 6):continue
  pinned=bool(counts[kind]%2)
  counts[kind]+=1
  yield i,b,pinned
def submit(tag,i,b,arm,pin):
 assert not Path('STOP').exists() and state()[:2]==[0,0]
 sid=('starfire24-'+tag+'-'+i) if pin else None
 print(tag,i,arm,pin,time.time(),flush=True)
 start=time.time()
 j=api('v1/chat/completions',dict(b,model='qwen4-35b-a3b'),sid)
 end=time.time()
 c=j['choices'][0];m=c['message'];u=j['usage']
 obs=api('metrics')['requests']
 match=[o for o in obs if o['prompt_tokens']==u['prompt_tokens'] and o['output_tokens']==u['completion_tokens'] and abs(o['time']-end)<2]
 r=dict(tag=tag,id=i,arm=arm,pin=pin,start=start,end=end,usage=u,finish_reason=c['finish_reason'],tool_calls=m.get('tool_calls'),refusal=bool(m.get('refusal')),content=m.get('content') if not b.get('tools') else None,slot=match[-1]['slot'] if len(match)==1 else None)
 print(json.dumps(r),file=log,flush=True)
 return r
def reuse(r):return r['usage']['prompt_tokens_details']['cached_tokens']
def main():
 seen=collections.defaultdict(list)
 for i,b,pin in screen():
  x=submit('screen',i,b,'low',pin)
  y=submit('screen',i,focus(b),'focus',pin)
  seen[pin].append(reuse(y)/x['usage']['prompt_tokens'])
 print('SCREEN',dict(seen),flush=True)
 assert len(seen[False])==len(seen[True])==4
 if mode=='control':return
 if not any(min(v)>.90 for v in seen.values()):
  print('NO_REUSE',flush=True);return
 pinned=min(seen[False])<=.90
 for tag in 'CD':
  for x in inputs(tag):
   i,b=x['id'],x['body']
   a=submit(tag,i,b,'low',pinned)
   if risk(b,a):
    g=focus(b)
    if g!=b:submit(tag,i,g,'focus',pinned)
if __name__=='__main__':
 assert __debug__ and mode in ('control','candidate')
 t0=int(sys.argv[2])
 pid=unit(service,'MainPID')
 assert pid!='0'
 monitor=open(mode+'.monitor','x');log=open(mode+'.jsonl','x')
 ready=threading.Event();threading.Thread(target=guard,daemon=True).start()
 assert ready.wait(12)
 main()
 print(mode,'COMPLETE',flush=True)
