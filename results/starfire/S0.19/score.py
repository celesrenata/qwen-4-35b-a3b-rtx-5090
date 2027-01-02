from grader import *
import gzip,math
from ground import ground
cases={};changed=set()
for s,i,b in map(json.loads,gzip.open('inputs.gz')):
 m=b['messages'];n=[l for a in m if a['role']=='tool' for l in a['content'].splitlines() if re.match('^# [A-Z_-]+: ',l)]
 c=case(i,m[-1]['content'],n,(len(m)-2)//4,4242 if s=='b' else 2000)
 c.truth['source']='\n'.join(x['content'] for x in m if x['role']=='tool')
 cases[i]=c
 if ground(b)!=b:changed.add(i)
assert len(cases)==290
arms=collections.defaultdict(dict)
for f in [P('archived.jsonl'),*sorted(P('.').glob('?-*.jsonl'))]:
 for r in read(f):arms[r['seed']+r['arm']][r['id']]=r
for r in read('../../release/raw/corpus_c6/responses.jsonl'):
 if r['test']=='toolcall':arms['alow'][r['id']]=r
def metrics(r):return t.score(cases[r['id']],r)['items'][0]
def good(r):return metrics(r)['score']==1
def reason(r):
 m=metrics(r)['metrics']
 if good(r):return 'pass'
 if m['n_calls']!=1:return 'count'
 if not m['tool_ok']:return 'tool'
 if not m['schema_ok']:return 'schema'
 return 'decoy' if m['decoy_arg'] else 'other'
def tokens(rows,k):return sum(r['usage'][k] for r in rows)
for name,arm in arms.items():
 a=list(arm.values())
 if not a:continue
 valid={r['id'] for r in a if good(r)}
 if name=='alow':assert valid==set(i for i in json.load(open('../../release/raw/corpus_grades.json'))['arms']['REL-c6']['validated_ids'] if i.startswith('toolcall'))
 print(name,len(a),collections.Counter(map(reason,a)),tokens(a,'completion_tokens'),'completion',tokens(a,'prompt_tokens'),'prompt',sum(r['usage'].get('prompt_tokens_details',{}).get('cached_tokens',0) for r in a),'cached')
 if name.endswith('ground'):
  for ref in [name[0]+'low',name[0]+'base']:
   base=arms.get(ref,{})
   if not set(arm)<=set(base):continue
   old={i for i in arm if good(base[i])}
   w,l=len(valid-old),len(old-valid)
   p=min(1.,2*sum(math.comb(w+l,j) for j in range(min(w,l)+1))/2**(w+l))
   print('vs',ref,'wins',w,'losses',l,'paired p',p,'decoys fixed',sum(reason(base[i])=='decoy' for i in valid-old))
  print('group',collections.Counter((i.split('-')[-2],i in valid) for i in arm),'unchanged',len(set(arm)-changed))
 if 'start' in a[0]:
  wall=max(r['end'] for r in a)-min(r['start'] for r in a)
  print('span',round(wall,2),'valid/h',round(len(valid)*3600/wall,2))
