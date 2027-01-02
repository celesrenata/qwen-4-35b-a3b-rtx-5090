from common21 import tok
from pathlib import Path
import json,re,gzip,hashlib,sys
cases=json.load(open('manifest.json'))
logs=re.findall(r'prompt (\d+) tokens = (\d+) reused \+ (\d+) read in (\d+) ms',Path('engine.log').read_text())
out=[]
for i,o in enumerate(map(json.loads,open('output.jsonl'))):
 c=cases[i]; n=c['n']
 assert o['name']==c['name'] and list(map(int,logs[i][:3]))==[n,0,n]
 raw=gzip.open(c['name']+'.gz','rt').read()
 assert raw.count(',')+1==n and hashlib.sha256(raw.encode()).hexdigest()==c['sha']
 fields=o['done'].split()
 assert int(fields[1])==len(o['ids']) and int(fields[2])==int(fields[14])==n and int(fields[8])==0
 s=tok.decode(o['ids'])
 final=s.split('</think>')[-1] if c['name'].endswith('off') or '</think>' in s else ''
 final=final.replace('<|im_end|>','').replace('<|endoftext|>','').strip()
 nums=set(re.findall(r'(?<!\d)\d{'+str(len(c['expected']))+r'}(?!\d)',final))
 ok=nums=={c['expected']}
 out.append(dict(name=c['name'],expected=c['expected'],answer=final,exact=final==c['expected'],correct=ok))
 print(c['name'],c['expected'],repr(final[:120]),ok)
if '--final' in sys.argv:
 assert len(out)==len(logs)==12
 Path('scored.json').write_text(json.dumps(out,indent=2))
