from pathlib import Path
import csv,json,os
def read(p):
 try:return json.loads(Path(p).read_text())
 except (ValueError,OSError):return {}
def pick(d,names):return {k:d[k] for k in names.split() if k in d}
rows=[]
for p in sorted(Path('runs').glob('*/invocation.json'),key=lambda p:p.stat().st_mtime):
 d=p.parent
 r=read(d/'result.json')
 s=pick(r,'status loaded exact crash min_expert_slots max_sessions_decoding_at_once overlap_window_s decode_tokps_overlap_total checks admission boot_gate_failures verdict correct graded n_ok n wall_s slots indexed tasks')
 if 'boot' in r:s.update(pick(r['boot'],'hot_cells total_cells expert_slots_boot vram_free_everything_mib'))
 if 'occupancy' in r:s['held']=sum(sum(x[:2]) for x in r['occupancy'] if x)
 if 'counters' in r:s.update(pick(r['counters'],'overflow_states hit_pct h2d_bytes'))
 if 'levels' in r:
  s['decode_tok_s']={c:v.get('accepted_output_tok_s') for c,v in r['levels'].items()}
  s['bad_levels']=[c for c,v in r['levels'].items() if v.get('errors') or not v.get('counts_agree')]
  s['prefill']=[pick(v,'target kind engine_reused engine_prefill_tok_s error') for v in r.get('prefill',[])]
 if d.name=='shared-d4':
  for label in ['grade1','candidate1','grade2','candidate2']:
   scores=next(iter(read(d/(label+'.json')).values()),{})
   s[label]=[sum(x['success'] for x in scores.values()),len(scores)]
 rows.append(dict(label=d.name,metrics=s))
stages={}
if Path('stages.jsonl').exists():
 for l in Path('stages.jsonl').read_text().splitlines():
  try:v=json.loads(l);stages[v['label']]=v
  except ValueError:pass
if Path('retries.jsonl').exists():
 for line in Path('retries.jsonl').read_text().splitlines():
  retry=json.loads(line)
  assert retry['label'] not in stages
  stages[retry['label']]=dict(retry,attempt_type='retry')
for r in rows:r.update(stages.get(r['label'],{}))
health={}
if Path('health.csv').exists():
 with open('health.csv') as f:
  for t in csv.DictReader(f):
   if t.get('frozen') not in ('0','1'):continue
   for k in ['GPU','Tctl','Tccd1','Tccd2','freeMiB','availableMiB']:
    op=min if k.endswith('MiB') else max
    health[k]=op(health.get(k,float(t[k])),float(t[k]))
log=Path('guard.log')
if log.exists():health['cooldowns']=log.read_text().count('cooldown')
data=dict(health=health,runs=rows,capacity=read('qualified-capacity.json'))
p=Path('summary.'+str(os.getpid()))
p.write_text(json.dumps(data,indent=2));p.replace('summary.json')
print(health)
for x in rows:print(x['label'],x.get('rc','unfinished'),str(x['metrics']))
