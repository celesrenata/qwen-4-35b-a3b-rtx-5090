from common import *
def review(name,go,engine,phase,mode,event,deadline):
 # Only retry infrastructure failures. Do not repeat an accuracy failure or expose a frozen split again.
 if name in ('layer5','capacity') or deadline-time.monotonic()<9000:return
 for arm,e in [('og',B),('new',engine)]:
  label=arm+'-'+name
  stage=next((json.loads(x) for x in open('stages.jsonl') if json.loads(x)['label']==label),None)
  if not stage or not stage['rc']:continue
  p=Path('runs')/label
  tail=(p/'run.log').read_text(errors='replace')[-3000:]
  if (p/'result.json').exists():continue
  if not any(i in tail for i in ('Connection refused','Remote end closed','timed out','Connection reset','server exited','Address already in use')):continue
  event('retry transport failure',label)
  time.sleep(5)
  go(name,arm,e,'-retry')

 # Both smoke Q first attempts rejected all four inputs before queue admission.
 # Retry Q alone with ~27k prompt tokens, same seeds, 2500 generation and 3 slots.
 if name.startswith('e4_') and os.environ.get('GPUQ_JOB')=='20261230-024146-foxfire61-overnight':
  for arm,e in [('og',B),('new',engine)]:
   label=arm+'-smoke-Q-retry1'
   if (D/'runs'/label).exists() or deadline-time.monotonic()<9500:continue
   event('retry smoke Q only',label,'target',27000)
   args='--max-running 3 --prefill 8192 --indexer-fp8 --expert-profile '+prof+' --spec 8 --drafter dflash2 --health-loading 503'
   phase(label,lambda o:['smoke_q_retry1.py','--engine',e,'--serve-py',SP,'--pack',pack,'--out',o,'--ctx',32768,'--sessions',3,'--server-args',args,'--phases','Q','--cancel',1,'--short',0,'--warm',2],mode if e!=B else '',300)
