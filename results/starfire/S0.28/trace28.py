import torch as t,os,sys,collections,json,ctypes
def profile(graph,meta):
 name=os.environ['PROFILE']
 meta[1]=32768
 for _ in range(8):graph.replay()
 t.cuda.synchronize()
 a,b=t.cuda.Event(enable_timing=True),t.cuda.Event(enable_timing=True)
 a.record()
 for _ in range(80):graph.replay()
 b.record();b.synchronize()
 print("replay us",a.elapsed_time(b)*1000/80,'allocated',t.cuda.memory_allocated()/1048576,'reserved',t.cuda.memory_reserved()/1048576,flush=True)
 with t.profiler.profile(activities=[t.profiler.ProfilerActivity.CPU,t.profiler.ProfilerActivity.CUDA]) as p:
  for _ in range(12):graph.replay()
  t.cuda.synchronize()
 events=[e for e in p.events() if e.device_type==t.autograd.DeviceType.CUDA]
 print('events',len(events),flush=True)
 if events:
  counts=collections.Counter(e.name for e in events)
  total=collections.Counter()
  for e in events:total[e.name]+=e.time_range.elapsed_us()
  with open(name+'.tsv','w') as f:
   for key,v in total.most_common(): print(round(v/12,3),round(counts[key]/12,2),key,sep='\t',file=f)
  p.export_chrome_trace(name+'.trace.json')
if __name__=='__main__':
 from graph26 import bind
 io=(ctypes.c_uint64*8)()
 bind(ctypes.addressof(io))

