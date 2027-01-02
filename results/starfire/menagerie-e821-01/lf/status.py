from score import *
for d in sorted(Path(Path('job.id').read_text().strip()).glob('*-*')):
 if not d.is_dir():continue
 a=load(d)
 print(d.name,len(a),sum(grade(x)['accepted'] for x in a),[r['case'] for r in a if grade(r)['accepted']],Counter(x['ended'] for x in a))
 for x in a:
  if 'lf' in x['case']:print(x['case'],x['checks'],[repr(c.get('native',{}).get('content','')[-5:]) for e in x['events'] for c in e['calls'] if c['name']=='write_to_file'])
