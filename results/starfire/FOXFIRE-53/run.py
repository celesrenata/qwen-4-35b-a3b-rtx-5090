from pathlib import Path
import json,subprocess as sp,os
W=Path('/tmp/ff49-build')
sp.run(['sha256sum','-c','ready.sha256'],cwd=W,check=True)
base=json.load(open('guard35.env'))
for key in ('BASALT_EXP_DRAFT_COST','SF35_FEASIBLE'):base.pop(key)
env=dict(os.environ,**base,ALT=str(W/'engine/bin/basalt'),MIN_FREE='1536',SF33_DIRECT='1',SF33_SLIM='1',PF='4096',RESIDENT='35260')
import hashlib
clock=Path('/tmp/sf39-celes/clock')
old=Path('../S0.39-40')
gold={r['prompt_hash']:r['ids'] for r in map(json.loads,open(old/'m4clock.jsonl'))}
assert hashlib.sha256(clock.read_bytes()).hexdigest()==(old/'binaries.txt').read_text().split()[0]
assert (W/'ready.sha256').read_bytes()==Path('ready.sha256').read_bytes()
sp.run(['sha256sum','-c','inputs.sha256'],check=True)
with open('parity.log','x') as f:
 sp.run([W/'obj/kv_stream_parity'],env=env,stdout=f,stderr=sp.STDOUT,timeout=120,check=True)
assert Path('parity.log').read_text().strip().endswith('PASS')
print('GPU parity PASS')
with open('moe.log','x') as f:
 sp.run([W/'obj/moe_ffn_parity'],env=env,stdout=f,stderr=sp.STDOUT,check=True,timeout=135)
assert 'SF45 exact' in Path('moe.log').read_text()
for label in ['A1','B1','B2','A2','B3','A3','A4','B4']:
 assert not Path('STOP').exists()
 env.update(ALT=str(W/'engine/bin/basalt'),SF45_LOW='0',SF45_MID='0',SF46_AUDIT='1')
 shapes=base['SF31_WARM'].split()
 import adaptive
 import time
 time.sleep(5)
 telemetry=["nvidia-smi","--query-gpu=timestamp,temperature.gpu,power.draw,clocks.sm,memory.free,utilization.gpu","--format=csv,noheader"]
 Path(label+".start").write_bytes(sp.check_output(telemetry))
 total,free=adaptive.sample(label)
 if label.startswith('B'):shapes=adaptive.select(shapes,total,free)
 env['SF31_WARM']=' '.join(shapes)
 print(label,'warming',len(shapes),'shapes')
 sp.run(['python3','-Bu','bench.py',label,'slim','matrix','1','1'],env=env,pass_fds=(8,),check=True,timeout=195)
 Path(label+".finish").write_bytes(sp.check_output(telemetry))
 rows=list(map(json.loads,open(label+'.jsonl')))
 assert (len(rows),sum(r['warm'] for r in rows))==((3,1) if label.endswith('p') else (14,2))
 for r in rows:
  if label=='A1' and r['prompt_hash'] not in gold:gold[r['prompt_hash']]=r['ids']
  assert r['ids']==gold[r['prompt_hash']]
  assert r['count']==sum(map(len,r['ids']))-sum(r['admission_tokens'])==sum(z[2] for z in r['events'])
  assert r['count']>0
 assert 'kv_resident=40960 ' in Path(label+'.info').read_text()
 assert not any(x in Path(label+'.log').read_text() for x in ('overflow=1','overflowed its slot','unspecified launch failure'))
 assert 'sf31: warm '+str(len(shapes))+' shapes' in Path(label+'.log').read_text()
 print(label,'validated',sum(r['c'] for r in rows))
print('PASS token parity and accounting')
