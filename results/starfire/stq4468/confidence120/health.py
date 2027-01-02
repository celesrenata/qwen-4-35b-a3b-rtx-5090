import json
import subprocess
import urllib.request
from hashlib import sha256
from pathlib import Path

def get(path, payload=None):
    req = urllib.request.Request('http://127.0.0.1:18081/' + path,
        data=json.dumps(payload).encode() if payload else None,
        headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=60) as response:
        return json.load(response)

subprocess.run(['systemctl','is-active','--quiet','foxfire-qwen4'],check=True)
unit_pid = subprocess.check_output(['systemctl','show','-p','MainPID','--value','foxfire-qwen4'],text=True).strip()
pid = subprocess.check_output(['pgrep','-P',unit_pid,'-x','basalt'],text=True).strip()
argv = Path('/proc',pid,'cmdline').read_bytes()
ready = get('ready')
model = get('v1/models')['data'][0]
if not ready['ready'] or model['meta']['n_ctx'] != 262144 or model['id'] != 'qwen4-35b-a3b':
    raise ValueError('unexpected service state')
reply = get('v1/chat/completions',dict(model=model['id'],messages=[dict(role='user',content='Reply only OK.')],
            max_tokens=128,temperature=0))['choices'][0]
ok = reply['message']['content'].strip() == 'OK' and reply['finish_reason']=='stop'
print(json.dumps(dict(ready=ready, model=model['id'],context=model['meta']['n_ctx'], pid=pid,
               engine=argv.split(b'\0')[0].decode(),argv_sha256=sha256(argv).hexdigest(),smoke=ok)))
if not ok:
    print(reply['finish_reason'], repr(reply['message']['content'][:60])); raise ValueError('smoke failed')
