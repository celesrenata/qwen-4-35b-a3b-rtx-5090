import sys,json,re,types,collections
from pathlib import Path as P
sys.path.insert(0,str(P('../../../../inkling-2-mini-rtx-5090/tools/inkling2-quality').resolve()))
from iq.tests import toolcall as t
def read(f):return map(json.loads,open(f))
def case(i,ask,notes,turns):
 _,ctx,idx=i.split('-');idx=int(idx)
 r=t.rngmod.rng(2000,'toolcall-v3',int(ctx)*1024,idx)
 sc=t.SCENARIOS_V3[idx%12]
 pair=r.choice(t.PAIRS3); asked=pair[0]
 others=r.sample([q for q in t.PROJECTS3 if q not in pair],2)
 planted,args=t.GEN_V3[sc](r,asked)
 assert all(s in notes for s in planted),(i,planted)
 r.sample(range(max(2,turns//4+1)),2)
 ds={k:[] for k in args}
 for p in [pair[1]]+others:
  dn,da=t._decoy_args(r,sc,p,args,t.GEN_V3)
  assert all(s in notes for s in dn),(i,dn)
  for k,v in da.items():ds[k].append(v)
  for _ in dn:r.randrange(turns)
 if sc in t._TITLE_ARG:
  k=t._TITLE_ARG[sc];args[k]=ask.split(chr(96))[1];ds[k]=[]
 return types.SimpleNamespace(case_id=i,truth=dict(tool=sc,args=args,decoys=ds,source='\n'.join(notes)),meta={'variant':'v3'})
cases={i:case(i,a,n,b) for i,a,n,b in read('fixture.jsonl')}
base=P('../../release/raw')
arms=collections.defaultdict(list)
for w in (6,16):arms['low'+str(w)]=[r for r in read(base/f'corpus_c{w}/responses.jsonl') if r['test']=='toolcall']
for label,r in read('variants.jsonl'):arms[label].append(r)
sets={}
for label,rows in arms.items():
 assert len(set(r['id'] for r in rows))==145
 counts=collections.Counter();ok=set(); fields=collections.Counter()
 for r in rows:
  i=r['id'];c=cases[i];item=t.score(c,r)['items'][0];m=item['metrics']
  if item['score']==1:ok.add(i);continue
  if m['n_calls']!=1:k='missing/multiple'
  elif not m['tool_ok']:k='wrong tool'
  elif not m['schema_ok']:k='schema'
  elif m['decoy_arg']:k='decoy'
  else:k='other value'
  counts[k]+=1
  for key in c.truth['args']:
   if not m['arg_'+key]:fields[key]+=1
 if label.startswith('low'):
  assert ok=={i for i in json.load(open(base/'corpus_grades.json'))['arms']['REL-c'+label[3:]]['validated_ids'] if i.startswith('toolcall')}
 sets[label]=ok
 print(label,len(ok),counts,fields.most_common(6),'tokens',sum(r['completion_tokens'] for r in rows),'wins/losses vs low',len(ok-sets['low6']),len(sets['low6']-ok))
for name in ['low6','high','xhigh']:
 print(name,collections.Counter((r['finish_reason'],len(r['tool_calls'] or [])) for r in arms[name] if r['id'] not in sets[name]))
 print('32/128',collections.Counter(i.split('-')[1] for i in sets[name]))
for name in ['high','xhigh']:
 print(name,'low failures with decoy fixed',sum(t.score(cases[r['id']],r)['items'][0]['metrics']['decoy_arg'] and r['id'] in sets[name] for r in arms['low6'] if r['id'] not in sets['low6']))
for label in ('high','xhigh'):
 use={i for i in cases if i.startswith('toolcall-128-')}
 print('Composite only, 128K',label,'remaining low',37+len(sets[label]&use)+len(sets['low6']-use),'of 185; tool completion tokens',sum(r['completion_tokens'] for k in ('low6',label) for r in arms[k] if (r['id'] in use)==(k==label)))
