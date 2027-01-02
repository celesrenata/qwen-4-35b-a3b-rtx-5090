from common import *
from needles import answers,lv
def run(*args,**kw):
 print('invoke',*args,flush=True)
 return sp.run(list(map(str,args)),check=True,**kw)
def script(f,*args,**kw):return run(sys.executable,'-Bu',f,*args,**kw)
def main(label,out,engine,res):
 mega=label.startswith('mega');n,w,p=shape(mega)
 base=['--engine',engine,'--serve-py',SP,'--pack',pack,'--out',out]
 telemetry=T/'phoenix/telemetry.sh'
 if label.startswith('corpus'):
  c=16 if '16' in label else 6
  with server(out,engine,vision='vision' in label,res=res):
   script(D/'inputs/tools/integrated/inkcmp/inkbench_d.py','--arm',out.name,'--out',out,'--work',D/'inputs/ink/work/work-qwen4.jsonl.gz','--plan',D/'inputs/ink/work/plan.json','--passes',f'{c}:full','--url',f'http://127.0.0.1:{port}')
  dest=out/f'L{c}-full'
  script(D/'grade.py',dest)
  meta=json.load(open(dest/'pass.json'))
  grades=json.load(open(dest/'grade.json'))
  meta['graded']=grades['by_test'];meta['correct']=grades['correct'];meta['n']=grades['n']
  meta['indexed']=(out/'server.out').read_text(errors='ignore').count('[recall]')
  write(out/'result.json',meta)
  assert meta['n_ok']==meta['n']==185
 elif label in ['native','spec','mega-speed','mega-native']:
  spec='native' not in label
  more=['--levels','1,2,4,6,8,12','--prefill-targets','8000,32000,64000,100000,128000,250000,512000,1000000'] if mega else []
  run('bash',telemetry,'start',out)
  try:script(T/'release/rel_bench.py',*base,'--label',out.name,'--server-args',flags(mega,spec,res),'--phases','D,P' if spec else 'D','--tel',out/'telemetry.csv',*more)
  finally:run('bash',telemetry,'stop',out)
  r=json.load(open(out/'result.json'));assert r['up'] and not r['crash'] and not r.get('error')
 elif label=='direct':
  os.environ['FF_SLOT_TRACE']=str(out/'slots.jsonl')
  with server(out,engine,res=res):
   script(D/'direct.py','--out',out/'result.json','--base',f'http://127.0.0.1:{port}/v1','--models',req('/v1/models')['data'][0]['id'],'--expect-context',262144)
 elif label=='vision':script(T/'release/vision_probe.py',*base,'--server-args',flags(res=res)+' --vision dynamic')
 elif label=='d3':script(T/'crown/spec_probe_crown.py',*base,'--prof',prof,'--modes','spec0,dflash8','--kinds','text,code,reasoning,json,tool','--conc','1,6','--eq-conc','6','--nreq','4','--extra','--kv nvfp4 --max-context 262144 '+extra(res=res))
 elif label=='d4':
  # This probe speaks directly to the raw engine, so both arms use the same compiled code.
  for rep in (1,2):
   script('inputs/scripts/run_v2_agent.py','tool','--tag','KV','--rep',rep,'--out',out,'--engine',D/'engine','--kv','nvfp4','--corpus','inputs/critical',env=dict(os.environ,FF_FLAGS='--max-context 262144 '+extra(res=res)))
   script('inputs/scripts/grade_toolcall.py','grade',out/f'tool-KV-rep{rep}.jsonl','--corpus','inputs/critical','--out',out/f'grade{rep}.json')
   script('grade_candidate.py','grade',out/f'tool-KV-rep{rep}.jsonl','--corpus','inputs/critical','--out',out/f'candidate{rep}.json')
  if 'foxfire65-worker.service' not in Path('/proc/self/cgroup').read_text() or os.getenv('GPUQ_JOB')!=Path('submission.txt').read_text().strip(): raise RuntimeError('wrong worker')
  for arm in ('raw','new'):
   first=D/'runs'/(arm+'-direct')
   if (first/'result.json').exists() or "RuntimeError: prior slots still busy" not in (first/'run.log').read_text():continue
   retry=D/'runs'/(arm+'-direct-retry1')
   retry.mkdir()
   write(retry/'invocation.json',dict(reason='trace mark index correction',original=first.name))
   t=time.monotonic()
   with open(retry/'run.log','w') as f:
    code=sp.run([sys.executable,'-Bu',str(D/'bench.py'),'direct',str(retry),str(D/('raw' if arm=='raw' else 'enhanced')),'40960'],env=dict(os.environ,FOXFIRE_RECALL='compact' if arm=='new' else ''),stdout=f,stderr=sp.STDOUT).returncode
   with open('retries.jsonl','a') as f:print(json.dumps(dict(label=retry.name,rc=code,seconds=time.monotonic()-t)),file=f)
   if code:raise RuntimeError('retry failed')
 elif label=='layer5':
  with server(out,engine,res=res):
   script(T/'phoenix/layer5/run.py','--base-url',f'http://127.0.0.1:{port}/v1','--model','qwen4','--split','final','--out',out/'scores',env=dict(os.environ,BASALT_L5_BWRAP='/nix/store/dk88liwfgr1c3zgv1ic54kd01x58if5q-bubblewrap-0.13.1/bin/bwrap'))
 elif label.startswith('e4'):
  _,ctx,count,target,seed=label.split('_')
  script(T/'leviathan/lv05_ctxprobe.py','run',*base,'--ctx',ctx,'--seeds',count,'--target',target,'--seed-start',seed,'--decoys',4,'--reasoning','low','--max-tokens',6000,'--arm','run=--indexer-fp8')
  z=json.load(open(out/'run/result.json'))
  slots=[s for r in z['items'] for s in r['slots']]
  write(out/'result.json',dict(correct=sum(int(s['ok']) for s in slots),slots=len(slots),decoy=sum(s['kind']=='decoy' for s in slots),indexed=(out/'run/server.out').read_text(errors='ignore').count('[recall]')))
  assert len(slots)==int(count)*3
 elif label.endswith('capacity'):
  script(T/'leviathan/basin_capacity.py',*base,'--prof',prof,'--tag',out.name,'--slot-contexts',f'{n}x{w}','--spec','dflash8','--indexer','fp8','--kv-resident',res,'--kv-ram-pool-mib',p,'--reserve',128,'--gen',6000,'--model',T/'leviathan/data_gpu_model.json','--prefill',8192)
 elif label in ('conc','mega-conc','mega-cancel','smoke','boundary'):
  small=label=='smoke';ctx=32768 if small else n
  phases={'mega-conc':'A,R,C,D','mega-cancel':'B','boundary':'X'}.get(label,'A,R,B,E,Q,X,C')
  args=extra(mega,res) if not small else '--max-running 3 --prefill 8192 --indexer-fp8 --expert-profile '+prof
  script(T/'phoenix/conc_probe.py',*base,'--ctx',ctx,'--sessions',3 if small else w,'--server-args',args+' --spec 8 --drafter dflash2 --health-loading 503','--phases',phases,'--cancel',1 if small else 2,'--short',4 if mega else 0,'--warm',2,env=dict(os.environ,PYTHONPATH=str(T/'leviathan')+':'+os.environ['PYTHONPATH']))
 elif label=='nsys':run('bash','nsys.sh',out,engine)
 else:raise ValueError(label)
if __name__=='__main__':main(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]),int(sys.argv[4]))
