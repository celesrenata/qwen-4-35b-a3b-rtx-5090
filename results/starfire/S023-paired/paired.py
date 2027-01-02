import sys,os,time,gzip,json,threading,subprocess as sp,re,collections
from pathlib import Path
sys.path[:0]=['../S0.19','../S0.21']
from run import api
from evidence import focus,needle
def cmd(*a):return sp.check_output(a,text=True,timeout=5).strip()
def state():
 m=api('metrics');e=m['engine'];v=m['live']
 assert (e['model'],e['batch_slots'],e['context'],e['kv'])==('qwen4-35b-a3b',16,262144,'nvfp4')
 return [v['slots']['active'],v['queued'],e['kv_host_mib']]
def unit(name,p):return cmd('systemctl','show',name,'-p',p,'--value')
def guard():
 try:
  while True:
   k=cmd('journalctl','-k','-b','--since','@'+str(t0),'--no-pager','-o','cat')
   assert not re.search('Xid|dmaAllocMapping|NV_ERR_NO_MEMORY|mapping multiple BARs|GPU is probably locked',k,re.I),k[-350:]
   assert unit('foxfire-qwen4','MainPID')==pid and unit('foxfire-front','ActiveState')=='inactive'
   q=cmd('nvidia-smi','-q','-d','MEMORY')
   free,bar=map(int,re.findall(r'Free\s+: (\d+) MiB',q)[:2])
   print(time.time(),free,bar,*state(),file=monitor,flush=True)
   assert free>256 and bar>8 and not Path('STOP').exists()
   ready.set();time.sleep(1)
 except BaseException as e:
  print('HALT',repr(e),flush=True);os._exit(42)
def plan(tag):
 counts=collections.Counter()
 for x in map(json.loads,gzip.open('../S0.21/'+tag+'-inputs.gz')):
  b=x['body'];kind='tool' if 'tools' in b else 'needle'
  key=(kind,x['tokens']>65536)
  order=['low','focus'] if (counts[key]+(tag=='D'))%2==0 else ['focus','low']
  counts[key]+=1
  for pos,a in enumerate(order):
   yield x['id'],a,pos,kind,b if a=='low' else (focus if kind=='tool' else needle)(b)
if __name__=='__main__':
 assert __debug__
 t0=int(time.time())-10
 pid=unit('foxfire-qwen4','MainPID')
 assert pid!='0'
 monitor=open('monitor.log','x')
 ready=threading.Event();threading.Thread(target=guard,daemon=True).start()
 assert ready.wait(10)
 for tag in 'CD':
  with open(tag+'.jsonl','x') as f:
   for n,(i,a,pos,kind,b) in enumerate(plan(tag)):
    assert state()[:2]==[0,0] and not Path('STOP').exists()
    start=time.time()
    print(tag,n,i,a,start,flush=True)
    j=api('v1/chat/completions',dict(b,model='qwen4-35b-a3b'))
    end=time.time();c=j['choices'][0];m=c['message']
    r=dict(id=i,arm=a,pos=pos,kind=kind,start=start,end=end,usage=j['usage'],finish_reason=c['finish_reason'],tool_calls=m.get('tool_calls'),content=m.get('content') if kind=='needle' else None)
    print(json.dumps(r),file=f,flush=True)
   assert n==309
 print('COMPLETE',flush=True)
