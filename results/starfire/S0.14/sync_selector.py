from pathlib import Path
import shutil
for f in Path('qsa').rglob('*'):
 if not f.is_file() or f.name.endswith('.orig'):continue
 t=Path('engine')/f.relative_to('qsa')
 if not t.exists() or f.read_bytes()!=t.read_bytes():
  print(t)
  shutil.copyfile(f,t)
