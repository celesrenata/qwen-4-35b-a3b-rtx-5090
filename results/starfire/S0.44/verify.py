import json,urllib.request,subprocess as sp
from pathlib import Path
def get(url):return json.load(urllib.request.urlopen('http://127.0.0.1:'+url,timeout=8))
assert get('18081/ready')['ready']
model=get('18081/v1/models')['data'][0]
assert model['id']=='qwen4-35b-a3b' and model['meta']['n_ctx']==262144
pid=sp.check_output(['systemctl','show','-p','MainPID','--value','foxfire-qwen4'],text=True).strip()
args=Path('/proc/'+pid+'/cmdline').read_bytes().decode().split('\0')
import hashlib
assert hashlib.sha256(Path("/proc/"+pid+"/cmdline").read_bytes()).hexdigest()==Path("original.argv.sha256").read_text().strip()
pid=sp.check_output(["pgrep","-P",pid,"-x","basalt"],text=True).strip()
raw_args=Path("/proc/"+pid+"/cmdline").read_bytes()
assert hashlib.sha256(raw_args).hexdigest()==Path("engine.argv.sha256").read_text().strip()
args=raw_args.decode().split("\0")
assert args[0]=='/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2/bin/basalt'
for key,want in {'--slot-contexts':'262144x16','--kv-resident':'35260','--kv':'nvfp4','--prefill':'8192','--drafter':'dflash2'}.items():
 assert args[args.index(key)+1]==want,key
print('production',pid,args[0],model['meta'],flush=True)
payload=dict(model=model['id'],messages=[dict(role='user',content='Reply only OK.')],max_tokens=128,temperature=0,stream=True)
req=urllib.request.Request('http://127.0.0.1:18081/v1/chat/completions',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
with urllib.request.urlopen(req,timeout=30) as r:
 raw=r.read().decode()
 assert r.status==200 and raw.strip().endswith('data: [DONE]')
 chunks=[json.loads(l[6:])['choices'][0] for l in raw.splitlines() if l.startswith('data: {')]
 msg=''.join(c['delta'].get('content') or '' for c in chunks)
 print('stream',r.status,msg,chunks[-1]['finish_reason'],'[DONE]')
 assert msg.strip()=='OK' and chunks[-1]['finish_reason']=='stop'
