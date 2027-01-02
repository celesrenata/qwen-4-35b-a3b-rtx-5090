"""Offline counterfactual only. Never execute, retry or rewrite any call."""
import json,re
def suspicious(b,r):
 try:
  return check(b,r)
 except (TypeError,ValueError,KeyError,AttributeError,IndexError):
  return False

def check(b,r):
 if r.get('finish_reason')!='tool_calls' or r.get('refusal') or r.get('error'):return False
 if b['messages'][-1]['role']!='user':return False
 q=b['messages'][-1]['content']
 names={x for x in re.findall(r'\bproject\s+([A-Za-z0-9_-]+)',q) if x!='name'}
 if len(names)!=1:return False
 calls=r.get('tool_calls') or []
 if len(calls)!=1:return False
 key=names.pop()
 pat=re.compile(r'(?<![\w-])'+re.escape(key)+r'(?![\w-])')
 selected=[line for m in b['messages'] if m['role']=='tool' for line in m['content'].splitlines() if len(line)<=240 and pat.search(line)]
 if not 1<=len(selected)<=8:return False
 evidence='\n'.join(selected+[q])
 args=calls[0]['function']['arguments']
 if isinstance(args,str):args=json.loads(args)
 if not isinstance(args,dict) or any(type(v) not in (int,str,bool) for v in args.values()):return False
 for v in args.values():
  if type(v) not in (int,str,bool):continue
  s=str(v).lower() if type(v)==bool else str(v)
  if not re.search(r'(?<![\w-])'+re.escape(s)+r'(?![\w-])',evidence):return True
 return False

