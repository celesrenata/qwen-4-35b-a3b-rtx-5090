# Run the scheduling code with synthetic results in isolated temporary directories.
import tempfile,os
from budget import *
source=(D/'controller.py').read_text()
code=compile(source[source.index('arms=['):],'controller.py','exec')
for scenario in ('success','retry','clamped','error','overflow','partial','no_experts'):
 with tempfile.TemporaryDirectory() as d:
  os.chdir(d)
  seen=[]
  def phase(label,args,mode,limit):
   seen.append(label)
   out=Path(label);out.mkdir()
   cmd=args(out);h=cmd[-1]
   b=dict(hot_cells=h,total_cells=1048576,expert_slots_boot=10240)
   if scenario=='clamped':b['hot_cells']=40960
   if scenario=='no_experts' or scenario=='retry' and h==24576:b['expert_slots_boot']=10191
   r=dict(status='pass',loaded=True,boot=b,ctxs=[ctx]*12,min_expert_slots=10240,exact=[True]*12,
          max_sessions_decoding_at_once=12,occupancy=[[ctx-6008,6000]]*12,counters={'overflow_states':int(scenario=='overflow')})
   if scenario=='partial':r['occupancy'].pop()
   write(out/'result.json',r)
   with open('stages.jsonl','a') as f:print(json.dumps(dict(rc=int(scenario=='error'))),file=f)
   return out
  env=dict(globals(),deadline=time.monotonic()+23100,event=lambda *a:None)
  try:exec(code,env)
  except SystemExit:assert scenario not in ('success','retry')
  else:assert scenario in ('success','retry')
  assert any(x.endswith('speed') for x in seen)==(scenario in ('success','retry'))
  print(scenario,len(seen))
  os.chdir(D)
