"""Offline flags only. Never issue requests or execute proposals."""
import re
from router import suspicious

def flag(body,row):
    if row.get('refusal') or row.get('error'):
        return 'keep'
    messages=body['messages']
    q=messages[-1]['content']
    if messages[-1]['role']!='user' or 'exactly one tool call' not in q.lower() or not body.get('tools'):
        return 'keep'
    calls=row.get('tool_calls') or []
    if not calls and row.get('finish_reason')=='stop':
        return 'missing'  # archive cannot reliably distinguish refusals
    if row.get('finish_reason')!='tool_calls':
        return 'keep'
    if len(calls)>1:
        return 'multiple'
    if suspicious(body,row):
        return 'original'
    # Prefer labelled notes to unrelated source text on an overflow.
    names=set(re.findall(r'\bproject\s+([A-Za-z0-9_-]+)',q))-{'name'}
    if len(names)!=1:
        return 'keep'
    pat=re.compile(r'(?<![\w-])'+re.escape(names.pop())+r'(?![\w-])')
    hits=[line for m in messages if m['role']=='tool' for line in m['content'].splitlines()
          if len(line)<=240 and pat.search(line)]
    if len(hits)>8:
        notes=[x for x in hits if re.match(r'^# [A-Z_-]+: ',x)]
        if 1<=len(notes)<=8 and suspicious(dict(body,messages=[dict(role='tool',content='\n'.join(notes)),messages[-1]]),row):
            return 'overflow'
    return 'keep'
