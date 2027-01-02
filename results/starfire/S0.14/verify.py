import json,sys,re,subprocess,hashlib
from pathlib import Path as P
assert __debug__
units=P('s015/data')
logs=list(units.glob('*.unitlog'))
assert len(logs)==7 and all('status=0/SUCCESS' in f.read_text() for f in logs)
assert '0 of 22' in (units/'dense_conv_norm_parity.unitlog').read_text()
assert 'stress 208 reads, 0 differ' in (units/'hc_fused_parity20.unitlog').read_text()
for name,n in [('both-budgets',30),('selftest',33)]:
 assert (units/('qsa_topk_parity--'+name+'.unitlog')).read_text().count('PASS context ')==n
for label in ['s014','s015','s015b','s015c']:
 d=P(label)/'data'
 assert json.loads((d/'result.json').read_text())['rc']=={'s015':4,'s015b':1}.get(label,0)
 assert json.loads((d/'restoration.jsonl').read_text().splitlines()[-1])['verdict']=='RESTORED'
 if label in ('s015','s015b'):continue
 arms=(['spec_a_4096','native_a_4096','native_b_5120','spec_b_5120','spec_c_5120','native_c_5120','native_d_4096','spec_d_4096'] if label=='s014' else ['spec_'+n+'_4096' for n in ['diag','off','fuse','route','route2','fuse2','off2','diag2']])
 assert [l.split()[1] for l in (d/'stdout').read_text().splitlines() if l.startswith('captured ')]==['c4_'+n for n in arms]
 profiles=[json.loads(l[8:]) for l in (d/'stderr').read_text().splitlines() if l.startswith('profile ')]
 assert len(profiles)==16
 assert [r["spec"] for r in profiles]==[1 if n.startswith("native") else 8 for n in arms for _ in range(2)]
 for r in profiles:
  assert (r['batch_slots'],r['max_context'],r['expert_slots'],r['kv'],r['arena_mib'])==(4,32768,10240,'nvfp4',2249)
 for f in d.glob('*.plan'):
  assert f.read_text().count('map=2f2e7a964d6c6c5d missing=0')==12
 subprocess.run([sys.executable,'analyze.py',str(d)],check=True)
print('PASS units, order, arm profiles, replay, restoration')
