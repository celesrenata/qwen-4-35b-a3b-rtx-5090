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
