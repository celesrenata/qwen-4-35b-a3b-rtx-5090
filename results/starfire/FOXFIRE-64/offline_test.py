from budget import *
import bench,guard,tempfile
from unittest.mock import patch
for f in D.glob('*.py'):compile(f.read_text(),str(f),'exec')
assert guard.transition(90,0,0)==0 and guard.transition(91,0,2)==302 and guard.transition(91,302,302)==602
assert not accepted(baseline,40960)
for h in (24576,20480):
 assert estimate(h)['estimated_net_mib']>=768
 r=dict(status='pass',ctxs=[ctx]*12,boot=dict(hot_cells=h,expert_slots_boot=10240),min_expert_slots=10240,exact=[True]*12,max_sessions_decoding_at_once=12,occupancy=[[ctx-6008,6000]]*12)
 assert accepted(r,h)
 for k,v in dict(min_expert_slots=10053,exact=[True]*11,occupancy=[[ctx-9,0]]*12,max_sessions_decoding_at_once=11,crash=True,session_errors=['error'],counters={'overflow_states':1}).items():
  assert not accepted(dict(r,**{k:v}),h)
 with tempfile.TemporaryDirectory() as d,patch.object(bench,'run') as run:
  for key in ['probe','capacity','native','speed','conc','cancel']:
   run.reset_mock()
   if key in ('native','speed'):write(Path(d)/'result.json',dict(up=True,crash=False))
   bench.main('mega-'+key,Path(d),previous/'enhanced',h)
   calls=[c.args for c in run.call_args_list if c.args[0]==sys.executable]
   assert len(calls)==1
   cmd=' '.join(map(str,calls[0]))
   assert f'--kv-resident {h}' in cmd and '1048576x12' in cmd and '--kv-ram-pool-mib 70000' in cmd,cmd
   assert ('--probe-only' in cmd)==(key=='probe')
   assert ('--spec dflash4' if key in ('probe','capacity') else '--spec 0' if key=='native' else '--spec 4') in cmd
   if key=='capacity':
    file=calls[0][2]
    src=file.read_text().split('def finish(code, status')[0]
    assert src.rstrip().endswith('res["preflight"] = pre')
    ns={'__file__':str(file)}
    with patch.object(sys,'argv',list(map(str,calls[0][2:]))):exec(src,ns)
    pre=ns['pre'];assert pre['feasible'] and pre['host_pool_fits'] and pre['host_committed_tokens']==12582912
    print('preflight',h,pre['host_pinned_kv_gib'],estimate(h))
print('PASS offline only')
