from common import *
from types import SimpleNamespace
import re,tempfile
from needles import answers,lv
iq=Path('/home/celes/sources/celesrenata/inkling-2-mini-rtx-5090/tools/inkling2-quality')
sys.path.insert(0,str(iq))
from iq.tests import toolcall as tt, codeedit as ce
def truth(x):
 idx=int(x['id'].split('-')[-1]);ctx=int(x['group'][:-1])*1024
 msgs=x['body']['messages'];q=msgs[-1]['content']
 r=tt.rngmod.rng(2000,'toolcall-v3',ctx,idx);scenario=tt.SCENARIOS_V3[idx%len(tt.SCENARIOS_V3)]
 pair=r.choice(tt.PAIRS3);r.sample([a for a in tt.PROJECTS3 if a not in pair],2)
 notes,args=tt.GEN_V3[scenario](r,pair[0]);src=''
 for note in notes:
  found=[m['content'] for m in msgs if m['role']=='tool' and note in m['content']]
  assert len(found)==1,(x['id'],note)
  src+=found[0]
 assert pair[0] in q
 if scenario in tt._TITLE_ARG:args[tt._TITLE_ARG[scenario]]=re.search(r'`([^`]+)`',q)[1]
 return SimpleNamespace(truth=dict(tool=scenario,args=args,source=src),meta=dict(variant='v3'),case_id=x['id'])
def codeparts(x):
 s=x['body']['messages'][-1]['content']
 multi='two complete corrected functions' in s[-340:]
 names=re.findall(r'function `(\w+)` in target(?:_[ab])?\.py',s[-400:])
 assert len(names)==1+multi,(x['id'],names)
 parts=[]
 for name,suffix in zip(names,['_a','_b'] if multi else ['']):
  tag='target'+suffix
  module=s.split(f'# ===== {tag}.py (contains a bug) =====\n')[-1].split(f'\n# ===== test_{tag}.py =====\n')[0]
  tests=s.split(f'\n# ===== test_{tag}.py =====\n')[-1].split(f'\n# ===== end of {tag}.py and test_{tag}.py =====')[0].replace(tag,'target')
  assert 'def '+name+'(' in module and 'unittest' in tests and len(module)<30000 and len(tests)<40000,(x['id'],len(module),len(tests))
  parts.append((module,tests,name))
 return parts
def grade(y,x):
 if not y.get('ok'):return False
 if x['test']=='needle':return all(g['ok'] for g in lv.grade(y.get('content'),answers(x['body'])))
 if x['test']=='toolcall':return tt.score(truth(x),y)['items'][0]['score']==1
 parts=codeparts(x);blocks=ce._BLOCK.findall(y.get('content') or '')
 return all(test_code(module,tests,name,blocks if len(parts)>1 else blocks[:1]) for module,tests,name in parts)
def test_code(module,tests,name,blocks):
 merged=next((a for a in (ce.splice(module,name,b) for b in blocks) if a is not None),None)
 if not merged:return False
 with tempfile.TemporaryDirectory() as td:
  (Path(td)/'target.py').write_text(merged);(Path(td)/'test_target.py').write_text(tests)
  bw='/nix/store/dk88liwfgr1c3zgv1ic54kd01x58if5q-bubblewrap-0.13.1/bin/bwrap'
  cmd=[bw,'--unshare-all','--die-with-parent','--new-session','--clearenv','--ro-bind','/nix/store','/nix/store','--proc','/proc','--dev','/dev','--tmpfs','/tmp','--ro-bind',td,'/src','--chdir','/src',str(Path(sys.executable).resolve()),'-B','-E','-s','-m','unittest','test_target']
  try:r=sp.run(cmd,capture_output=True,timeout=10)
  except sp.TimeoutExpired:return False
  if b'bwrap:' in r.stderr:raise RuntimeError(r.stderr[:300])
  return r.returncode==0 and b'\nOK' in r.stderr and not b'Ran 0 tests' in r.stderr
if __name__=='__main__':
 xs={x['id']:x for x in corpus()}
 for x in xs.values():
  if x['test']=='toolcall':truth(x)
  if x['test']=='codeedit':codeparts(x)
 print('validated source labels',len(xs))
 if len(sys.argv)>1:
  out=Path(sys.argv[1]);result={};ok=collections.Counter()
  for y in map(json.loads,open(out/'responses.jsonl')):
   x=xs[y['id']];result[x['id']]=grade(y,x)
   ok[x['test']]+=result[x['id']]
  write(out/'grade.json',dict(correct=sum(result.values()),n=len(result),by_test=ok,items=result));print(ok)
