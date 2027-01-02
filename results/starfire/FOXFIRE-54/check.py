from common21 import *
for extra in [dict(reasoning_effort='low'),dict(chat_template_kwargs=dict(enable_thinking=False)),dict(reasoning_effort='off')]:
 try:
  ids=encode(dict(messages=[dict(role='user',content='hello')],**extra))
  print(ids,repr(tok.decode(ids)))
 except Exception as e:print(e)
