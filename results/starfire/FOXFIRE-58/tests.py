from serve.engine.process import ProcessEngine
from serve.prompt import PromptText
from unittest.mock import Mock
import os
os.environ['FOXFIRE_TOOL_CONTINUATION']='1'
e=object.__new__(ProcessEngine)
e.info={'text_prompt':1};e.batch=16;e.gen=5;e.max_context=262144;e.alive=lambda:True
e._reset_read=e._reset_windows=lambda:None
e._send=Mock();e._hold_prompt=Mock(return_value=(42,261374))
e._generate_batched=lambda *a,**kw:iter([a[2]])
p=PromptText(None,'test')
lease=e.begin_tool_reply(p)
assert list(e.generate_batched(p,704,{},None))==[None,261374]
lease['suffix'].extend([11,22,33])
assert list(e.generate_batched(p,701,{},None))==[261377]
assert len(p)==261374 and e._hold_prompt.call_count==1
e._send.assert_not_called()
e.end_tool_reply(p,lease)
e._send.assert_called_once_with('PFREE 42')
e._send.reset_mock()
lease=e.begin_tool_reply(p)
gen=e.generate_batched(p,704,{},None);next(gen);gen.close()
e.gen+=1
e.end_tool_reply(p,lease);e._send.assert_not_called()
lease=e.begin_tool_reply(p)
gen=e.generate_batched(p,704,{},None);next(gen);gen.close()
e.end_tool_reply(p,lease);e._send.assert_called_once_with('PFREE 42')
assert e.begin_tool_reply(PromptText(None,'test',tail='t')) is None
os.environ['FOXFIRE_TOOL_CONTINUATION']='0'
assert e.begin_tool_reply(p) is None
print('PASS lease lifecycle, cancellation, generation changes, fallback, length')
