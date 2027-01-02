import subprocess as sp,time,os,json
from pathlib import Path
for tag in ('stock','wide','half'):
 assert not Path('STOP').exists()
 print('launch',tag)
 time.sleep(4)
 sp.run(['python3','-Bu','run.py',tag],pass_fds=(8,),timeout=950,check=True)
print('PASS campaign')
