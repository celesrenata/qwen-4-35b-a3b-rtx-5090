from runner import *
import urllib.request,signal,socket,contextlib
portroot=Path('/tmp/opencode/starfire/stq4468/port')
python='/nix/store/8pkczgiqdxnjliiq54dyqagaw0gys061-python3-3.14.10-env/bin/python'
model=Path('/home/celes/.local/share/starfire/packs/58b1cbd6/Qwen4-35B-A3B-STQ-4.000bpw-24GB.basalt')
bins=Path('/tmp/opencode/starfire/trace24.JSD1CN/validate28/shared')
assert os.getuid()==1000 and os.environ['GPUQ_JOB'] and __debug__
assert sp.run(['systemctl','is-active','--quiet','foxfire-qwen4']).returncode==3
os.environ.update(GIT_AUTHOR_DATE='2027-01-02T06:00:00Z',GIT_COMMITTER_DATE='2027-01-02T06:00:00Z')
assert json.loads(Path('inputs/config.json').read_text())==dict(**cfg,system=system)
dest=D/os.environ['GPUQ_JOB']
dest.mkdir()
def sample(binary):
 lines=sp.check_output(['nvidia-smi','--query-compute-apps=pid,used_gpu_memory','--format=csv,noheader,nounits'],text=True).splitlines()
 apps=[tuple(map(int,s.split(','))) for s in lines]
 assert len(apps)==1 and Path('/proc',str(apps[0][0]),'exe').resolve()==binary,apps
 return apps[0]
@contextlib.contextmanager
def engine(arm,folder):
 binary=bins/arm
 with socket.socket() as sock,(folder/'server.log').open('w') as log:
  sock.bind(('127.0.0.1',0));sock.listen()
  port=sock.getsockname()[1];os.environ['E821_PORT']=str(port)
  cmd=[python,'-B',str(D/'launch.py'),'--listen-fd',str(sock.fileno()),'--model',str(model),'--engine-bin',str(binary),'--alias',MODEL,'--gpu','0','--kv','nvfp4','--max-context','262144','--max-running','1','--kv-pool','full','--prefill','4096','--prompt-cache','0','--adapt-every','0','--expert-cache','10240','--expert-profile','data/profiles/qwen4exp-40x256.prof']
  (folder/'launch.json').write_text(json.dumps(cmd))
  p=sp.Popen(cmd,env=dict(os.environ,TRACE_FILE=str(folder/'raw.jsonl')),cwd=portroot,stdout=log,stderr=log,pass_fds=(sock.fileno(),),start_new_session=True)
  sock.close()
  try:
   for _ in range(100):
    if p.poll()!=None:raise RuntimeError('server exited')
    try:
     with urllib.request.urlopen(f'http://127.0.0.1:{port}/health',timeout=1) as reply:
      if json.load(reply).get('loaded'):break
    except OSError:pass
    time.sleep(.5)
   else:raise RuntimeError('server readiness timeout')
   warm=ask('warm',[dict(role='user',content='Read main.py now using read_file.')],cfg['tools'])
   (folder/'warm.json').write_text(json.dumps(warm))
   assert warm.get('usage') and warm.get('timings') and not warm.get('error'),str(warm)[:300]
   pid,mib=sample(binary)
   (folder/'actual.json').write_text(json.dumps(dict(pid=pid,mib=mib,argv=Path('/proc',str(pid),'cmdline').read_bytes().decode().split(chr(0)))))
   yield binary
  finally:
   if p.poll() is None:
    os.killpg(p.pid,signal.SIGTERM)
    try:p.wait(timeout=12)
    except sp.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
for history,arm in ([('short','fp32')] if 'trace' in dest.name else [('short','fp32'),('short','fixed'),('long','fixed'),('long','fp32')]):
 folder=dest/(history+'-'+arm);folder.mkdir()
 print(folder,time.strftime('%T'),flush=True)
 with engine(arm,folder) as binary,tempfile.TemporaryDirectory() as tmp:
  for c in cases:
   k=c[0]
   if 'trace' in dest.name and k not in ('lf','no-lf'):continue
   root=Path(tmp)/k;sha=prepare(root,c)
   assert packet(c,sha)==Path('inputs',k+'.packet').read_text()
   uid=hashlib.sha256((history+k+sha).encode()).hexdigest()[:12]
   x=run(c,root,sha,arm,history,uid)
   x['pid'],x['mib']=sample(binary)
   (folder/(uid+'.json')).write_text(json.dumps(x))
   print(k,x['ended'],len(x['events']),x['mib'],round(x['seconds'],2),flush=True)
   if x['events'][-1].get('error'):raise RuntimeError(str(x['events'][-1])[:240])
