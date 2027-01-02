from fixtures import cases
from review import load
from test_wire import tools,_wire_message
from serve.models.qwen4 import _wire_tool
from serve.tool_calls import parse_tool_call
import sys,re,json
from pathlib import Path
sys.path.extend(['/tmp/opencode/starfire/stq4468/port/tools','../../longfix16k'])
import tok
tk=tok.load('/home/celes/.local/share/starfire/packs/58b1cbd6/Qwen4-35B-A3B-STQ-4.000bpw-24GB.basalt')
schema=next(t['function'] for t in tools if t['function']['name']=='write_to_file')
targets={x[0]:x[5] for x in cases}
data=[]
for idfile in sys.argv[1:]:
 root=Path(Path(idfile).read_text().strip())
 for folder in sorted(root.glob('*-*')):
  bycase={a['case']:a for a in load(folder)}
  if len(bycase)<17 and idfile=="job.id":continue
  traces=[json.loads(l) for l in (folder/'raw.jsonl').read_text().splitlines()]
  assert len(traces)==1+sum(len(a['events']) for a in bycase.values())
  i=1
  for k,*_ in cases:
   if k not in bycase:continue
   a=bycase[k]
   for turn,e in enumerate(a['events'],1):
    t=traces[i];i+=1
    assert tk.decode(t['ids'])==t['raw']
    for c in e['calls']:
     if c['name']!='write_to_file':continue
     args=json.loads(''.join(c['chunks']))
     assert args==c['native'] and set(args)=={'path','content'}
     raw=t['raw'].split('<|im_end|>')[-2] if t['raw'].endswith('<|im_end|>') else t['raw']
     pieces=re.findall(r'(<function=write_to_file>.*?</function>)',raw,re.S)
     parsed=[parse_tool_call(body,_wire_tool(schema)).arguments for body in pieces]
     matches=[p for p in parsed if p.get('path')==args['path'] and p.get('content','')+('\n' if p.get('final_newline') is True else '')==args['content']]
     assert matches,(folder,k,turn,parsed,args)
     p=matches[0]
     if k.startswith('lf') or k=='no-lf':
      data.append(dict(job=root.name,session=folder.name,case=k,turn=turn,line=i,token_count=len(t['ids']),raw=raw,
           flag=p.get('final_newline'),body=p['content'],sse=args['content'],native=c['native']['content'],exact=args['content']==targets[k]))
  print(folder,i-1,'response token streams decoded')
Path('trace-report.json').write_text(json.dumps(data,indent=2))
