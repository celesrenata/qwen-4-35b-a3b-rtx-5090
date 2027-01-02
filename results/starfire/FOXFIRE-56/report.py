from pathlib import Path
import csv,statistics
s=list(csv.DictReader(open('summary.csv')))
rows=list(csv.DictReader(open('trials.csv')))
with open('README.md','w') as f:
 def p(x):print(x,file=f)
 p("""# FOXFIRE 56 — constrained outputs and adaptive effort

Each policy ran the same 32 tasks, with two fresh seeds, four context budgets and four task types. JSON tasks required an ordered three-bin lookup or tracing a lot to its hub, bay and bin. Tool tasks required choosing among three synthetic functions with all three typed arguments, either by direct lookup or by following the shipment through a hub and bay. No functions were executed.

| Policy | Correct | Valid | Attempts | Generated | Mean tokens | Mean s | Median s | P95 s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|""")
 for r in s:
  if r['group']=='all':p('| '+' | '.join(r[k] for k in ['arm','correct','valid','attempts','tokens','mean_tokens','mean_seconds','median_seconds','p95_seconds'])+' |')
 p("""
| Budget | Effort | Correct | JSON | Calls | Mean s | Mean time to first generated token, s |
|---|---|---:|---:|---:|---:|---:|""")
 for k in ('4','64','128','256'):
  for arm in ('off','low','high','xhigh','adaptive'):
   a=[r for r in rows if r['arm']==arm and r['k']==k]
   right=lambda tasks:sum(int(r['correct']) for r in a if r['task'] in tasks)
   avg=lambda key:statistics.mean(float(r[key]) for r in a)
   p(f"| {k}K | {arm} | {right(['tool','route','chain','multi'])}/8 | {right(['chain','multi'])}/4 | {right(['route','tool'])}/4 | {avg('seconds'):.3f} | {avg('first'):.3f} |")
 p("""
## Interpretation and reproduction

Adaptive selects off for direct tool calls and low for other tasks based on known task class. It retries at the next level on incomplete or malformed output, implausible identifier formats, repeated bin codes or a mismatched lot. Selection has no answer-key access. This is a benchmark policy using known classes, not a deployed classifier.

Generated tokens include reasoning, terminal tokens and any retries. Timing starts at the engine request write and ends after parsing and checks, including prompt processing, generation and all attempts. It excludes input preparation, HTTP transport, loading and queue delay. The first generated token can be internal reasoning. Requests ran singly in shuffled order with fixed 4,096-cell decode and 2,048-cell prompt selection. K denotes 1,024 tokens. Each window reserves 1,536 tokens with a generation cap of 1,504.

Grammar was enabled in the production binary through its native GEN interface. A separate enum probe required a value absent from its prompt and is excluded from scored results. Every scored request used a schema or required tools grammar with actual masking checked in engine logs. Valid means a complete parsed object with exactly the required string fields or one recognized tool call with the required string fields and no surrounding prose. Correct also requires the exact expected values and tool and a normal stop. Different seeds and lengths use different ledgers. Each cell has only two seeds and one timing per question. No unconstrained control was run.

See trials.csv for answers, expected values and cost per request. summary.csv groups the same measurements by context and task. inspect_inputs.py verifies the ledger keys. evaluate.py --final audits reads and timing. replay.py re-parses the raw output with the deployed tokenizer using tok.sh. No production changes.
""")
