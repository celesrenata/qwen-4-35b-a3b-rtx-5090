import sys,os,time,threading,json,gzip,re,subprocess as sp,urllib.request,hashlib,collections
from pathlib import Path
sys.path[:0]=['../S0.21','../S0.22-replay','../S0.20']
from evidence import focus
from policy import flag
mode=sys.argv[1]
port=18084
expected=-1 if mode=='control' else 846
service="sf25-http"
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
import http.client,socket
def submit(tag,i,b,arm,cap):
 assert state()[:2]==[0,0]
 body=json.dumps(dict(b,model='qwen4-35b-a3b')).encode()
 h=http.client.HTTPConnection('127.0.0.1',port,timeout=100)
 h.connect()
 sk=h.sock
 def cancel():
  try:sk.shutdown(socket.SHUT_RDWR)
  except OSError:pass
 timer=threading.Timer(cap,cancel)
 start=time.monotonic()
 if cap:timer.start()
 try:
  h.request('POST','/v1/chat/completions',body,{'Content-Type':'application/json'})
  res=h.getresponse()
  assert res.status==200,res.status
  raw=res.read()
 except (ConnectionError,http.client.HTTPException) as err:
  if not cap or time.monotonic()-start<cap:raise
  raw=None
 finally:
  timer.cancel();h.close()
 dt=time.monotonic()-start
 late=bool(cap and dt>=cap)
 while state()[:2]!=[0,0]:
  assert time.monotonic()-start<dt+15
  time.sleep(.025)
 r=dict(tag=tag,id=i,arm=arm,cap=cap,late=late,dt=dt,cost=time.monotonic()-start)
 if not late:
  j=json.loads(raw);c=j['choices'][0];m=c['message']
  r.update(usage=j['usage'],finish_reason=c['finish_reason'],tool_calls=m.get('tool_calls'),refusal=bool(m.get('refusal')),content=m.get('content') if not b.get('tools') else None)
 print(json.dumps(r),file=log,flush=True)
 print(tag,i,arm,cap,late,round(r['cost'],3))
 return r
def main():
 prev=json.load(open('../S0.24/pairs.json'))
 sample={(x['tag'],x['i']) for x in prev if x['used']}
 assert len(sample)==52
 for tag in 'CD':
  sample.update((tag,x['i']) for x in sorted([r for r in prev if r['tag']==tag and not r['used']],key=lambda x:hashlib.sha256(x['i'].encode()).digest())[:6])
 j=0
 for tag in 'CD':
  for x in inputs(tag):
   i,b=x['id'],x['body']
   if (tag,i) not in sample:continue
   a=submit(tag,i,b,'low',0)
   assert a['usage']['prompt_tokens']==x['tokens']
   if risk(b,a) and focus(b)!=b:
    submit(tag,i,focus(b),'focus',3+2*((j+int(sys.argv[3]))%2))
   j+=1
 assert j==64
if __name__=='__main__':
 assert __debug__ and mode in ('control','candidate')
 t0=int(sys.argv[2])
 pid=unit(service,'MainPID')
 assert pid!='0'
 mode+=sys.argv[3]
 monitor=open(mode+'.monitor','x');log=open(mode+'.jsonl','x')
 ready=threading.Event();threading.Thread(target=guard,daemon=True).start()
 assert ready.wait(12)
 main()
 print(mode,'COMPLETE',flush=True)
