import sys,os,struct,queue,tempfile
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path
with tempfile.NamedTemporaryFile() as f:
 f.write(struct.pack('<d',0));f.flush()
 os.environ['FF64_PAUSE_FILE']=f.name
 from serve.engine import process as p
 from serve.engine import ff64_clock as c
 assert Path(p.__file__).resolve()==Path(sys.argv[1]+'/serve/engine/process.py').resolve()
 now=1000.
 def update(value):assert os.pwrite(f.fileno(),struct.pack('<d',value),0)==8
 class Lines:
  step=0
  def get(self,timeout):
   global now
   self.step+=1
   if self.step<=2:
    now+=301;update(300*self.step);raise queue.Empty
   if self.step==3:return 'OK'
   now+=timeout;raise queue.Empty
 eng=SimpleNamespace(proc=None,lines=Lines(),silence_s=5,_batch_timeout=lambda *a:TimeoutError())
 with patch.object(c.time,'monotonic',lambda:now):
  assert p.ProcessEngine._drain_control(eng,'OK')=='OK'
  assert p._active_time()==1002
  try:p.ProcessEngine._drain_control(eng,'OK')
  except TimeoutError:assert p._active_time()==1007
  else:raise AssertionError('watchdog failed')
 print(sys.argv[1],'two 300s pauses excluded, real silence timed out')
