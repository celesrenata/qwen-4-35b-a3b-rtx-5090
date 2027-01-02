from pathlib import Path
import json,subprocess as sp,os
W=Path('/tmp/sf41-build')
sp.run(['sha256sum','-c','ready.sha256'],cwd=W,check=True)
base=json.load(open('guard35.env'))
for key in ('BASALT_EXP_DRAFT_COST','SF35_FEASIBLE'):base.pop(key)
env=dict(os.environ,**base,ALT=str(W/'engine/bin/basalt'),MIN_FREE='1536',SF33_DIRECT='1',SF33_SLIM='1',PF='4096',RESIDENT='35260')
with open('parity.log','x') as f:
 sp.run([W/'obj/kv_stream_parity'],env=env,stdout=f,stderr=sp.STDOUT,timeout=100,check=True)
assert Path('parity.log').read_text().strip().endswith('PASS')
assert not Path('STOP').exists()
sp.run(['python3','-Bu','bench.py','reuse41','slim','matrix','1','1'],env=env,pass_fds=(8,),check=True,timeout=140)
gold={r['prompt_hash']:r['ids'] for r in map(json.loads,open('../../S0.39-40/m4clock.jsonl'))}
rows=list(map(json.loads,open('reuse41.jsonl')))
assert [r['k'] for r in rows]==[1,16,64]
for r in rows:
 assert r['ids']==gold[r['prompt_hash']]
 assert r['count']==sum(map(len,r['ids']))-sum(r['admission_tokens'])==sum(z[2] for z in r['events'])
 assert r['count']>0
assert 'kv_resident=40960 ' in Path('reuse41.info').read_text()
assert not any(x in Path('reuse41.log').read_text() for x in ('overflow=1','overflowed its slot','unspecified launch failure'))
print('PASS token parity and accounting')
