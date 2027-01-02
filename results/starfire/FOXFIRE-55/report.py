import json,csv,re
from pathlib import Path
data=json.load(open('scored.json'))
rows=[r for r in data if r['arm']!='stock']
with open('trials.csv','w') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]))
 w.writeheader()
 w.writerows(rows)
with open("README.md","w") as f:
 def p(s):print(s,file=f)
 p("""# FOXFIRE 55 — randomized long-context evaluation

Two randomized synthetic ledgers per task and context, tested with off and low reasoning on the same comparison executable. Each arm uses the same token IDs per prompt. Budgets change FP8 decode and verification only. Prompt selection stays at 2,048 cells. The engine logs confirm 40,960 resident KV cells, DFlash2 width 8 and 16 slots with one active request. Each window reserves 512 tokens with a 480-token generation limit. Cold GEN probes use the deployed tokenizer, template and parser. They do not exercise HTTP grammar enforcement or execute external tools.

| Decode cells | Effort | Ordered triples | Two hops | Three hops | Exact calls | Content | Strict | Output tokens |
|---|---|---|---|---|---|---|---|---|""")
 for arm in ['wide','half']:
  for e in ['off','low']:
   a=[r for r in rows if r['arm']==arm and r['effort']==e]
   def score(group,metric='correct'):return f"{sum(r[metric] for r in group)}/{len(group)}"
   values=[4096 if arm=='wide' else 2048,e]+[score([r for r in a if r['task']==t]) for t in ['multi','hop2','hop3','tool']]+[score(a),score(a,'strict'),sum(r['tokens'] for r in a)]
   p('| '+' | '.join(map(str,values))+' |')
 p("""
An ordered triple requires exactly the three requested six-digit values in order. Hop answers require the correct bin as the only distinct six-digit value. Conflicting answers fail even if later corrected. Tool scoring requires a single parsed call with the right name and complete typed arguments. Strict also requires a JSON array of strings, bare six digits or a call without prose as applicable.

The stock check uses one seed with reasoning off at 4K and 256K across all four tasks. It is excluded from the table. See audit.txt for token parity, summary.txt for paired changes and trials.csv for visible answers. The small sample, fixed budget order and different ledgers across lengths limit generalization. No production changes.
""")
