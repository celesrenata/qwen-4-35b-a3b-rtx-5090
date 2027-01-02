from serve.engine.process import ProcessEngine,GPROMPT_KEY,GRAMMAR_KEY,EngineError
from serve.prompt import PromptText
from unittest.mock import Mock
e=object.__new__(ProcessEngine);e.batch=16;e.gen=1;e.info={'text_prompt':1};e.max_context=262144;e.alive=lambda:True
e._reset_read=e._reset_windows=lambda:None
e._send=Mock();e._hold_prompt=Mock(return_value=(42,261374))
e._generate_batched=lambda *a,**kw:iter([a[4][GPROMPT_KEY]])
p=PromptText(None,'øabc!!!',tail='!!!',cuts=[0])
assert e.mark_forced_tail(p,3) and p.byte_cuts()==[0,5]
assert list(e.generate_batched(p,704,{GRAMMAR_KEY:{'kind':'tool'}},None))==[None,261371]
assert p._ids is None
e._send.assert_called_once_with('PFREE 42')
for n in (0,261374,261375):
 assert e.mark_forced_tail(p,n)
 try:list(e.generate_batched(p,704,{GRAMMAR_KEY:{'kind':'tool'}},None))
 except EngineError:pass
 else:raise AssertionError()
assert e._send.call_count==4
assert not e.mark_forced_tail(PromptText(None,'abc'),1)
print('PASS forced grammar boundary, byte cuts, no Python encode, invalid length, cleanup')
