import threading,time,os
from serve.service import Service
from serve.prompt import PromptText
from serve.engine.process import ProcessEngine
e=object.__new__(Service); e._json_cv=threading.Condition()
p=PromptText(None,'hello');p.n=261370;p._mixed_effort='low'
cancel=threading.Event()
def run(opening=False):
 start=time.monotonic();e._mixed_wait(p,cancel,opening,10);return time.monotonic()-start
e._json_active=set()
assert max(run(),run(True))<.03
e._json_active=set(range(4))
assert run()<.03
def swap():
 with e._json_cv:
  e._json_active=set(range(20,28));e._json_cv.notify_all()
threading.Timer(.04,swap).start()
assert .02<run(True)<.16
threading.Timer(.04,cancel.set).start()
assert .025<run()<.14
cancel.clear()
assert .48<run()<.64
p._mixed_effort='high'
assert .26<run()<.4
p.n=3321
assert .04<run(True)<.15
os.environ.pop('FOXFIRE_TOOL_CONTINUATION',None)
os.environ['FOXFIRE_ADAPTIVE_MIXED']='1'
x=object.__new__(ProcessEngine);x.info={'text_prompt':1};x.batch=16
lease=x.begin_tool_reply(p);assert lease;x.end_tool_reply(p,lease)
print('PASS adaptive flag, small queue, tool only, wake, cancel, bounded deadline, effort, context')
