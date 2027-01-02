from common import *
sys.path.insert(0,str(T/'leviathan'))
import basin_model as bm
previous=D.parent/'FOXFIRE-61'
model=json.loads((T/'leviathan/data_gpu_model.json').read_text())
baseline=json.loads((previous/'runs/new-mega-capacity/result.json').read_text())
ctx,n,pool=shape(True)
def estimate(h):
 floor=bm.kv_auto_pick(n,4,selection_cells=4099)[1]
 if h<floor or h%4: raise ValueError('unsafe cell count')
 boot=baseline['boot']
 assert baseline['ctxs']==[ctx]*n and boot['hot_cells']==40960 and boot['expert_slots_boot']==10053
 host=bm.host(model,[ctx]*n,pool_mib=pool)
 assert host['pool_fits'] and host['committed_tokens']==n*ctx
 delta=n*(bm.slot_bytes(model,ctx,40960)-bm.slot_bytes(model,ctx,h))/2**20
 # One extra expert blob accounts for rounding in the original slot count.
 cost=(10241-boot['expert_slots_boot'])*model['terms']['expert_blob_mib']
 return dict(hot=h,estimated_reclaimed_mib=round(delta,2),estimated_net_mib=round(delta-cost,2),host_gib=host['pinned_kv_bytes']/2**30,logical_tokens=n*ctx)
def accepted(r,h):
 return (r.get('status')=='pass' and r.get('ctxs')==[ctx]*n and
  r.get('boot',{}).get('hot_cells')==h and r['boot'].get('expert_slots_boot')==10240 and
  r.get('min_expert_slots')==10240 and r.get('exact')==[True]*n and
  r.get('max_sessions_decoding_at_once')==n and len(r.get('occupancy',[]))==n and
  all(x and sum(x[:2])==ctx-8 for x in r['occupancy']) and not r.get('crash') and
  not r.get('counters',{}).get('overflow_states') and not any(r.get('session_errors') or []))
if __name__=='__main__':
 for h in (40960,28672,26624,24576,20480):print(json.dumps(estimate(h)))
