from common import *
import shutil,tempfile
for patch,tree in [('update.patch','candidate'),('enhanced.patch','candidate62')]:
 with tempfile.TemporaryDirectory() as t:
  d=Path(t)
  for f in ['serve/service.py','serve/engine/process.py']:
   (d/f).parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(B/f,d/f)
  sp.run(['git','apply',D/patch],cwd=t,check=True)
  for f in ['serve/service.py','serve/engine/process.py','serve/recall.py']:
   assert (d/f).read_bytes()==(D/tree/f).read_bytes()
   compile((d/f).read_text(),f,'exec')
  print('verified',patch,hashlib.sha256((D/patch).read_bytes()).hexdigest())
