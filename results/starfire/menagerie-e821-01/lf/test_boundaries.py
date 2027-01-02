"""Qwen4 adapter boundary cases in addition to test_wire.py."""
from test_wire import parse,field,tools,Qwen4Parser,Qwen4Template,MARK
from serve.models.qwen4 import Qwen4,_wire_message
from copy import deepcopy
import json,unittest
class Boundaries(unittest.TestCase):
 def test_client_field(self):
  ts=deepcopy(tools)
  fn=next(t['function'] for t in ts if t['function']['name']=='write_to_file')
  fn['parameters']['properties']['final_newline']={'type':'string'}
  self.assertEqual(Qwen4().grammar_tools(ts),ts)
  e=parse(field('content','z')+field('final_newline','true'),True,1,ts)
  self.assertEqual(e[-1].call.arguments,{'path':'a','content':'z','final_newline':'true'})
  self.assertIn('tool_start',[v.kind for v in e])
 def test_no_synthetic_lf_for_other_tools(self):
  parser=Qwen4Parser(False,[t['function'] for t in tools],True)
  ev=parser.feed(MARK['<tool_call>']+'\n<function=attempt_completion>\n'+field('result','{"content":"a"}')+'</function>\n'+MARK['</tool_call>'])+parser.finish()
  self.assertIn('tool_args',[v.kind for v in ev])
  self.assertEqual(ev[-1].call.arguments,{'result':'{"content":"a"}'})
 def test_no_write_on_cap(self):
  parser=Qwen4Parser(False,[t['function'] for t in tools],True)
  ev=parser.feed(MARK['<tool_call>']+'\n<function=write_to_file>\n'+field('path','a')+'<parameter=content>\nabc')+parser.finish(capped=True)
  self.assertFalse(any(x.kind.startswith('tool_') for x in ev))
 def test_byte_roundtrip(self):
  for v in ['a','\n','\r\n','\n\n','abc\n\n','\\n','a\t ','\nfoo\r\n','é\n']:
   msg=dict(role='assistant',tool_calls=[dict(function=dict(name='write_to_file',arguments=dict(path='a',content=v)))])
   wire=_wire_message(msg)['tool_calls'][0]['function']['arguments']
   for step in range(1,15):
    ev=parse(field('content',wire['content'])+field('final_newline',json.dumps(wire['final_newline'])),True,step)
    self.assertEqual(ev[-1].call.arguments['content'],v)
    self.assertEqual(len(ev),1)
if __name__=='__main__':unittest.main()
