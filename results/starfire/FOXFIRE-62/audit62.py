from budget import *
floor=40960 # FP8 qsa_kv_resident_min in src/models/qwen4exp/decode/layer.cpp
rows=[]
for h in (24576,20480):
 r=json.loads((D/'runs'/f'new-r{h}-mega-capacity'/'result.json').read_text())
 b=r['boot']
 actual=b['hot_cells']
 assert actual==max(h,floor) and r['status']=='boot_gate_failed'
 rows.append(dict(requested=h,effective=actual,expert_slots=b['expert_slots_boot'],shortfall=10240-b['expert_slots_boot'],slot_bytes_delta=sum(baseline['boot']['slot_bytes'])-sum(b['slot_bytes'])))
print(json.dumps(rows,indent=2))
