from pathlib import Path
import sys,json,hashlib
root=Path('/tmp/opencode/starfire/stq4468/port')
sys.path.extend([str(root),str(root/'tools'),'../../longfix16k'])
from tok import load
from serve.models.qwen4 import Qwen4Template
t=load('/home/celes/.local/share/starfire/packs/58b1cbd6/Qwen4-35B-A3B-STQ-4.000bpw-24GB.basalt')
cfg=json.loads(Path('inputs/config.json').read_text())
data={}
for hist in ['short','long']:
 counts={}
 for f in sorted(Path('inputs').glob('*.packet')):
  packet=f.read_text()
  sha=packet.split('Base ')[1].split('.')[0]
  uid=hashlib.sha256((hist+f.stem+sha).encode()).hexdigest()[:12]
  instruction=cfg['contract'].replace('PACKET',packet)
  if hist=='long':instruction=Path('inputs/prefix.txt').read_text()+instruction
  msg=[dict(role='system',content=cfg['system']),dict(role='user',content='Run ID '+uid+'\n'+instruction)]
  text,plain,cuts=Qwen4Template().render_spans(msg,cfg['tools'],reasoning_effort='off')
  counts[f.stem]=len(t.encode(text,parse_special=True,plain=plain,cuts=cuts))
 print(hist,min(counts.values()),max(counts.values()))
 data[hist]=counts
Path('inputs/tokens.json').write_text(json.dumps(data,indent=2))
