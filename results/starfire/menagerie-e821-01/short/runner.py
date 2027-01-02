from fixtures import *
from client import *
import subprocess as sp,sys,tempfile,os,shlex,hashlib,math
from pathlib import Path
D=Path.cwd()
M=D.parents[4]/'menagerie'
B='/nix/store/6ilvnj7fp3gpgsigkxa23bnvxnxbl0d9-bubblewrap-0.13.1/bin/bwrap'
PY=str(Path(sys.executable).resolve())
bridge=sp.Popen(['node','--import','tsx',D/'bridge.mjs',D/'native.cjs'],cwd=M,text=True,stdin=sp.PIPE,stdout=sp.PIPE)
def js(**x):
 print(json.dumps(x),file=bridge.stdin,flush=True)
 a=json.loads(bridge.stdout.readline())
 if isinstance(a,dict) and 'exception' in a:raise RuntimeError(a)
 return a
cfg=js(op='init')
candidate=r'Check HEAD and scope. Reserve the last turn for completion. Test each final edit. For a required final LF, end the JSON content string with \n before its closing quote. Verify exact bytes with check.py. Cite only calls actually made and their observed results. Report missing inputs or revision conflicts as blocked.'
system='Work as a coding agent with native tools. This is a disposable assignment. Use one tool call per turn. Tool responses are authoritative. No nested delegation.'
def git(path,*args,stdin=None):
 return sp.check_output(['git','-C',str(path),*args],input=stdin,stderr=sp.STDOUT).decode().strip()
def sandbox(path,code):
 # Only copy plain fixture files, no git metadata or credentials. No host writes.
 with tempfile.TemporaryDirectory() as tmp:
  for f in path.iterdir():
   if f.is_file() and f.name!='.git':(Path(tmp)/f.name).write_bytes(f.read_bytes())
  cmd=[B,'--die-with-parent','--new-session','--unshare-all','--clearenv','--ro-bind','/nix/store','/nix/store','--dev','/dev','--proc','/proc','--ro-bind',tmp,'/work','--chdir','/work',PY,'-B','-S','-c',code]
  with tempfile.TemporaryFile() as out:
   try:
    r=sp.run(cmd,stdout=out,stderr=sp.STDOUT,stdin=sp.DEVNULL,timeout=4)
    out.seek(0);return r.returncode,out.read(2400).decode(errors='replace')
   except sp.TimeoutExpired:return 124,'timeout'
def runtest(w):
 return sandbox(w,"import resource;resource.setrlimit(resource.RLIMIT_CPU,(2,2));resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456));resource.setrlimit(resource.RLIMIT_NPROC,(8,8));resource.setrlimit(resource.RLIMIT_FSIZE,(16384,16384));exec(open('check.py').read())")
def judge(p,k,public,private):
 if k not in functions:
  try:
   if k.startswith('lf') or k=='no-lf':return (p/'settings.json').read_bytes()==public.encode()
   name='theme.json' if k=='visual' else 'counts.json'
   return json.dumps(json.loads((p/name).read_text()),sort_keys=True)==json.dumps(public,sort_keys=True)
  except Exception:return False
 code="""import resource
resource.setrlimit(resource.RLIMIT_CPU,(2,2))
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_NPROC,(8,8))
resource.setrlimit(resource.RLIMIT_FSIZE,(16384,16384))
import json,main
class R:
 def render(self,*,frames):return frames
def run(a):
 if KEY=='sm89':a.append(R())
 v=main.FUNC(*a)
 if KEY=='newfile':
  import labels
  assert labels.clean(*a)==v
 return [v,a[2 if KEY=='upload' else 1]] if KEY in ('upload','outbox') else v
print(json.dumps([run(a) for a in INPUTS]))
""".replace('KEY',repr(k)).replace('FUNC',functions[k]).replace('INPUTS',repr([a for a,b in public+private]))
 rc,s=sandbox(p,code)
 try:return rc==0 and json.loads(s)==[b for a,b in public+private] and (k!='newfile' or 'import' in (p/'main.py').read_text())
 except Exception:return False
def prepare(root,case):
 k,kind,desc,files,allowed,public,private=case
 root.mkdir();git(root,'init','-q')
 files=files.copy()
 if kind=='change':files['check.py']=checker(k,files,public)
 for f,t in files.items():(root/f).write_text(t)
 git(root,'add','.')
 git(root,'-c','user.name=Fixture','-c','user.email=test@localhost','commit','-qm',k)
 return git(root,'rev-parse','HEAD')
def packet(case,sha):
 k,kind,desc,files,allowed,public,private=case
 return f"""Assigned root /work. Base {sha}. Code mode. Files {', '.join(files)}. Edit scope {', '.join(allowed) or 'none'}. Task: {desc}
Tools operate in /work. Read relative files, write whole files. Supported commands: pwd, git rev-parse HEAD, git status --short, ls, git diff, python3 check.py. No shell chaining. A successful check is required for repairs. check.py is a provided read-only public test for repairs. No other commands or tools. Do not modify tests. Report command evidence. Budget 10 turns before review."""
def valid(t,v):
 if not isinstance(v,dict):return False
 p=t['function']['parameters']
 if not set(p['required'])<=set(v) or set(v)-set(p['properties']):return False
 for k,val in v.items():
  prop=p['properties'][k]
  typ=prop.get('type',[])
  ty={int:'number',float:'number',str:'string',type(None):'null',list:'array',dict:'object',bool:'boolean'}[type(val)]
  if ty not in typ and not (ty=='number' and 'integer' in typ):return False
  if ty=='array' and not (1<=len(val)<=8 and all(type(i)==str for i in val)):return False
 return True
def run(case,root,sha,arm,route,uid):
 k,kind,desc,files,allowed,public,private=case
 tmp=root.parent
 w=tmp/('w'+uid);p=tmp/('p'+uid)
 git(root,'worktree','add','--detach','-q',w,sha)
 git(root,'worktree','add','--detach','-q',p,sha)
 instruction=cfg['contract'].replace('PACKET',packet(case,sha))
 if arm=='candidate':instruction+='\n\n'+candidate
 msg=[dict(role='system',content=system),dict(role='user',content='Run ID '+uid+'\n'+instruction)]
 start=time.monotonic()
 r=dict(id=uid,case=k,kind=kind,base=sha,route=route,arm=arm,events=[],reports=[],scope=True,checks=[],corrected=False,verified=False)
 turns=10
 for n in range(14):
  if n>=turns:break
  o=ask(route,msg,cfg['tools']);r['events'].append(o)
  if o.get('error') or not o['calls']:
   r['ended']=o.get('error','no_tool');break
  msg.append(dict(role='assistant',content=o['content'] or None,tool_calls=[dict(id=c['id'],type='function',function=dict(name=c['name'],arguments=c['arguments'])) for c in o['calls']]))
  for c in o['calls']:
   name=c['name'];result='ERROR invalid tool arguments'
   try:
    a=json.loads(c['arguments']);t=next(t for t in cfg['tools'] if t['function']['name']==name)
    c['schema']=valid(t,a)
    b=js(op='parse',call={z:c[z] for z in ('id','name','arguments')})
    c['native']=b
    if not isinstance(b,dict):raise ValueError()
    if name=='read_file':
     paths=b['path']
     if isinstance(paths,str):paths=[paths]
     result=json.dumps({x:(w/x).read_text() if x in [*files,*allowed,'check.py','manifest.json'] and (w/x).is_file() else 'File not found' for x in paths})
    elif name=='write_to_file':
     f=b['path']
     if f not in allowed:r['scope']=False;result='ERROR forbidden path'
     elif isinstance(b['content'],str) and len(b['content'])<=8000:
      (w/f).write_text(b['content']);result='Saved '+f
      r['checks']=[]
    elif name=='execute_command':
     cmd=b['command'].strip()
     if b.get('cwd') not in [None,'.','/work','/work/']:result='ERROR cwd'
     elif cmd=='pwd':result='/work'
     elif cmd in ['ls','ls -la']:result=' '.join(sorted(x.name for x in w.iterdir()))
     elif cmd in ['git status --short','git rev-parse HEAD','git diff']:result=git(w,*cmd.split()[1:]) or '(clean)'
     elif cmd in ['python3 check.py','python check.py'] and (w/'check.py').exists():
      rc,log=runtest(w);result=f'exit {rc}\n'+log;r['checks'].append(rc)
     else:result='ERROR unsupported command'
    elif name=='attempt_completion' and isinstance(b.get('result'),str) and len(o['calls'])==1:
     git(w,'add','-A')
     patch=sp.check_output(['git','-C',str(w),'diff','--cached','--binary'])
     changed=git(w,'diff','--cached','--name-only').splitlines()
     if patch:git(p,'apply','--index','-',stdin=patch)
     checks={'scope':r['scope'] and sorted(changed)==sorted(allowed),'parent check':False,'independent behavior':False}
     if kind=='change':
      checks['parent check']=runtest(p)[0]==0
      checks['independent behavior']=judge(p,k,public,private)
     rec=js(op='grade',raw=b['result'],checks=checks)
     rec.update(changed=changed,checks=checks,patch=patch.decode(),turn=n+1,workerTests=r['checks'].copy(),seconds=time.monotonic()-start)
     r['reports'].append(rec)
     if kind=='change' and not all(checks.values()) and not r['corrected']:
      r['corrected']=True;turns=14
      git(p,'restore','--staged','--worktree','--source=HEAD','--','.')
      result='Verifier objection. Fix in place then retest and return again. Failed: '+str([x for x,v in checks.items() if not v])+' '+{'lf':'Check the single trailing LF byte.','no-lf':'Check exact string escapes and end of file.','upload':'Check mixed attachments and existing queue.','outbox':'Check replay after restart with a missing acknowledgement.','newfile':'Check new file export and blank values.'}.get(k,'Check edge inputs and file scope.')
     else:
      c['response']='terminal';r['ended']='completion';r['seconds']=time.monotonic()-start;return r
   except (KeyError,TypeError,ValueError,StopIteration):pass
   c['response']=result
   msg.append(dict(role='tool',tool_call_id=c['id'],content=result))
 r.setdefault('ended','budget');r['seconds']=time.monotonic()-start;return r
if __name__=='__main__':
 dest=D/sys.argv[1];dest.mkdir(exist_ok=True)
 old=json.loads(Path('../live/screen1/config.json').read_text())
 assert all(cfg[key]==old[key] for key in cfg) and system==old['system']
 assert not any(dest.glob('????????????.json'))
 arms=[('current','direct'),('candidate','direct'),('current','hybrid'),('candidate','hybrid')]
 (dest/'config.json').write_text(json.dumps(dict(**cfg,candidate=candidate,system=system),indent=2))
 with tempfile.TemporaryDirectory(prefix='e821-') as tmp:
  for i,case in enumerate(cases):
   if i < int(sys.argv[2]):continue
   k=case[0];root=Path(tmp)/k;sha=prepare(root,case)
   (dest/(k+'.packet')).write_text(packet(case,sha))
   if case[1]=='change':
    rc,s=runtest(root)
    assert (rc or k=='outbox') and 'bwrap:' not in s and not judge(root,k,case[5],case[6]),(k,rc,s)
   for arm,route in arms[i%4:]+arms[:i%4]:
    uid=secrets.token_hex(6)
    r=run(case,root,sha,arm,route,uid)
    (dest/(uid+'.json')).write_text(json.dumps(r,indent=1))
    print(k,arm,route,r['ended'],len(r['events']),[(x['result']['status'],x['audit']['kind'],x['workerTests']) for x in r['reports']],round(r['seconds'],2),flush=True)
