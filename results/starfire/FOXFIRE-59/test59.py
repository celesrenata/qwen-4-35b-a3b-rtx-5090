import threading,time
from serve.service import Service
e=object.__new__(Service);e._json_cv=threading.Condition();e._json_active=set()
cancel=threading.Event()
def measure():
 start=time.monotonic()
 e._yield_to_json(cancel)
 return time.monotonic()-start
for n in [0,1,3]:
 e._json_active=set(range(n));assert measure()<.05
e._json_active=set(range(8))
def swap():
 with e._json_cv:
  e._json_active=set(range(10,20));e._json_cv.notify_all()
threading.Timer(.05,swap).start()
assert .035<measure()<.25
threading.Timer(.03,cancel.set).start()
assert .02<measure()<.2
cancel.clear()
assert .73<measure()<1
print('PASS bypass, snapshot, wake, cancellation, deadline')
