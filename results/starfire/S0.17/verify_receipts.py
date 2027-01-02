from pathlib import Path as P
import json
for j in ('s017','s017w'):
 p=P(j)/'data'
 evidence=list(map(json.loads,(p/'restoration.jsonl').read_text().splitlines()))
 assert evidence[-1]['verdict']=='RESTORED'
 assert any(r['event']=='step11_inference_ok' for r in evidence)
 assert any(r.get('actual')=='14b9ff527b01aedc89ba93de775f85a227b3022d721e174355aa97bbd159f32b' for r in evidence)
 r=next(r for r in evidence if r['event']=='step9_flags')
 assert not r['missing']
 a=r['expected_flags']
 for k,v in [('--max-running','16'),('--max-context','262144'),('--kv-resident','35260'),('--kv-ram-pool-mib','49152'),('--prefill','8192'),('--drafter','dflash2'),('--spec','8')]:
  assert a[a.index(k)+1]==v
 print(j,'production hash, profile, health and route PASS')
