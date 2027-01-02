from common21 import tok
import json,re,sys
from pathlib import Path
cases=json.load(open("manifest.json"))
rows=[]
for i,r in enumerate(map(json.loads,open('output.jsonl'))):
 c=cases[i]
 assert r['name']==c['name']
 fields=r['done'].split()
 assert int(fields[2])==c['n']
 s=tok.decode(r['ids'])
 final=s.split('</think>')[-1] if c['effort']=='off' or '</think>' in s else ''
 final=final.replace('<|im_end|>','').replace('<|endoftext|>','').strip()
 nums=re.findall(r'(?<!\d)\d{6}(?!\d)',final)
 correct=final==c['expected']
 category='exact' if correct else 'format' if set(nums)=={c['expected']} else 'distractor' if c['task']!='single' and len(set(nums))==1 and nums[0] in c['others'] else 'unfinished' if not final else 'other'
 rows.append(dict(name=c['name'],task=c['task'],k=c['k'],depth=c['depth'],effort=c['effort'],expected=c['expected'],answer=final,category=category,exact=correct,tokens=len(r['ids']),raw=s))
 print(c['name'],category,c['expected'],repr(final if '--full' in sys.argv else final[:40]),len(r['ids']))
if '--final' in sys.argv:
 assert len(rows)==len(cases)==54
 Path('scored.json').write_text(json.dumps(rows,indent=2))
