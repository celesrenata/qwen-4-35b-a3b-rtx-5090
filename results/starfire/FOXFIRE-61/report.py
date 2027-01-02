import csv,json,time,hashlib,os
from pathlib import Path
def read(p):
 try:return json.loads(Path(p).read_text())
 except (OSError,ValueError):return {}
def select(r,keys):
 return {k:r[k] for k in keys.split() if k in r}
def snapshot():
 rows=[json.loads(x) for x in open('stages.jsonl') if x.endswith('\n')]
 health=list(csv.DictReader(open('health.csv')))
 temps={key:max(float(r[key]) for r in health if r.get('frozen')) for key in ['Tctl','Tccd1','Tccd2','GPU','watts']}
 temps['cooldowns']=Path('guard.log').read_text().count('cooldown')
 temps['min_free_vram_mib']=min(float(r['freeMiB']) for r in health if r.get('frozen'))
 temps['min_available_ram_mib']=min(int(r['availableMiB']) for r in health if r.get('frozen'))
 decision=read('decision.json')
 candidate=decision.get('candidate','undecided')
 out=['# FOXFIRE 61 overnight comparison','',time.strftime('%F %T %Z'),'',f'Selected serving tree **{candidate}**. The original Qwen4 weights and compiled inference engine are unchanged. Retrieval scores for the update include quoted excerpts selected from the input.','',f'Peak CPU {max(temps[k] for k in ("Tctl","Tccd1","Tccd2")):.2f} °C. Peak GPU {temps["GPU"]:.2f} °C. Five-minute cooldown intervals {temps["cooldowns"]}.','', 'Exit 0 means the harness finished. Scores, errors and occupancy determine qualification.','','| Run | Exit | Seconds | Measurements |','|---|---:|---:|---|']
 totals={};followups={}
 for row in rows:
  label=row['label'];p=Path('runs')/label;r=read(p/'result.json')
  stats=select(r,'correct slots tasks perfect historical indexed decoy graded n_ok n status exact max_sessions_decoding_at_once decode_tokps_overlap_total wall_s errors')
  if 'occupancy' in r:stats['held']=sum(sum(x[:2]) for x in r['occupancy'] if x)
  if 'levels' in r:stats['decode_tok_s']={c:d.get('accepted_output_tok_s') for c,d in r['levels'].items()};stats['bad_levels']=[c for c,d in r['levels'].items() if d.get('errors') or not d.get('counts_agree')]
  if r.get('prefill'):stats['prefill']=[select(q,'target kind engine_reused engine_prefill_tok_s error') for q in r['prefill']]
  if 'verdict' in r:stats['verdict']=r['verdict']
  if label.endswith('-direct') and 'checks' in r:
   stats['failed_checks']=[k for k,v in r['checks'].items() if not v]
   stats['seventeen']=select(r.get('seventeen',{}),'all_ok extra_waited_for_a_finish first_finish_after_s last_first_token_after_s')
  if label.endswith('-layer5'):
   l5=read(p/'scores/summary.json')
   stats.update(select(l5.get('summary',{}),'n_tasks first_attempt_success eventual_success fabricated_execution_tasks corrective_interventions'))
   stats['misses']=[t.get('task_id') for t in l5.get('grades',[]) if not t.get('eventual_success')]
  if label.startswith('followup-') and '-e4_' in label and row['rc']==0 and 'slots' in r and label[-1].isdigit():
   a=followups.setdefault(label.split('-')[1],[0,0]);a[0]+=r['correct'];a[1]+=r['slots']
  if label.startswith(('og-e4_','new-e4_')) and row['rc']==0 and 'slots' in r and not label.endswith('-retry'):
   a=totals.setdefault(label.split('-')[0],[0,0]);a[0]+=r['correct'];a[1]+=r['slots']
  row['metrics']=stats
  text=json.dumps(stats,ensure_ascii=False).replace('|','/').replace('\n',' ') if stats else 'See run.log and probe artifacts'
  out.append(f'| {label} | {row["rc"]} | {row["seconds"]:.1f} | {text} |')
 for a,(x,y) in totals.items():out+=['',f'{a} E4 retrieval scored {x}/{y} codes so far out of 720 scheduled.']
 for a,(x,y) in followups.items():out+=['',f'Exploratory E4 {a} scored {x}/{y} codes so far out of 108 scheduled. These prompts are shared across excerpt lengths.']
 data=dict(e4_followups=followups,candidate=candidate,corpus_pass=decision.get('corpus_pass'),health=temps,e4=totals,stages=rows)
 for path,content in [('summary.json',json.dumps(data,indent=2)),('REPORT.md','\n'.join(out)+'\n')]:
  tmp=Path(path+'.'+str(os.getpid()));tmp.write_text(content);tmp.replace(path)
if __name__=='__main__':snapshot()
