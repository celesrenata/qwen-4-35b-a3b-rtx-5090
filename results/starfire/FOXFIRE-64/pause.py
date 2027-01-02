import mmap,os,struct,time
from pathlib import Path
def open_clock():
 path=os.environ.get('FF64_PAUSE_FILE')
 if not path:return None
 with open(path,'rb') as f:return mmap.mmap(f.fileno(),8,access=mmap.ACCESS_READ)
clock=open_clock()
def active_time():
 if clock is None:return time.monotonic()
 # The guard writes only after all readers are frozen. Retry if this read straddled a pause.
 while True:
  a=clock[:]
  now=time.monotonic()
  if clock[:]==a:return now-struct.unpack('<d',a)[0]
