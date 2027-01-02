import json,sys,os,unittest
from pathlib import Path
d=Path(__file__).resolve().parent
sys.path.insert(0,'/tmp/opencode/starfire/stq4468/port')
import serve
serve.__path__.insert(0,str(Path(__file__).resolve().parent/"candidate/serve"))
import serve.models
serve.models.__path__.append(str(Path(serve.__file__).parent/'models'))
from serve.models.qwen4 import Qwen4Parser,Qwen4Template,MARK,_wire_message
tools=json.loads((d/'inputs/config.json').read_text())['tools']
def parse(text,stream,step,ts=tools):
 p=Qwen4Parser(False,[t['function'] for t in ts],stream)
 text=MARK['<tool_call>']+'\n<function=write_to_file>\n<parameter=path>\na\n</parameter>\n'+text+'</function>\n'+MARK['</tool_call>']
 events=[]
 for i in range(0,len(text),step):events+=p.feed(text[i:i+step])
 events+=p.finish()
 return events
def field(name,v):return f'<parameter={name}>\n{v}\n</parameter>\n'
class Tests(unittest.TestCase):
 def test_wire(self):
  for v in ['','abc','\\n','x\n','\n','a\nb','x\r','é','{"raw":"a"}']:
   for flag in ['true','false','']:
    for step in [1,3,7,2048]:
     for stream in [True,False]:
      events=parse((field('final_newline',flag) if flag else '')+field('content',v),stream,step)
      self.assertEqual([e.kind for e in events],['tool_call'])
      self.assertEqual(events[0].call.arguments,dict(path='a',content=v+('\n' if flag=='true' else '')))
 def test_grammar(self):
  from serve.models.qwen4 import Qwen4
  from serve.service_load import ServiceLoad
  from types import SimpleNamespace
  service=SimpleNamespace(grammar_engine=True,grammar=True,dialect=Qwen4())
  spec=ServiceLoad.grammar_for(service,[t["function"] for t in tools],"auto",tools,None)
  params=next(t["function"]["parameters"] for t in spec["tools"] if t["function"]["name"]=="write_to_file")
  self.assertIn("final_newline",params["required"])
  self.assertEqual(params["properties"]["final_newline"]["type"],"boolean")
 def test_prompt(self):
  prompt=Qwen4Template().render([dict(role='user',content='Hi')],tools,reasoning_effort='off')
  self.assertIn('final_newline',prompt)
  self.assertNotIn('final_newline',str(tools))
 def test_history(self):
  for v in ['x\n\n','x','x\r\n','']:
   msg=dict(role='assistant',tool_calls=[dict(function=dict(name='write_to_file',arguments=json.dumps(dict(path='a',content=v))))])
   args=_wire_message(msg)['tool_calls'][0]['function']['arguments']
   self.assertEqual(args['content']+'\n'*args['final_newline'],v)
if __name__=='__main__':unittest.main()
