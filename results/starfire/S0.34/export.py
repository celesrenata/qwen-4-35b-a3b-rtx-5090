import difflib
from pathlib import Path
base=Path("/tmp/sf33-celes/frozen/engine")
test=Path("/tmp/sf33-celes/gdn34")
parts=[]
for p in sorted([test/'CMakeLists.txt']+[f for d in ['include','src','tests'] for f in (test/d).rglob('*') if f.suffix in ['.cpp','.cu','.hpp','.cuh']]):
 if not p.is_file():continue
 f=p.relative_to(test);b=base/f
 if b.exists() and b.read_bytes()==p.read_bytes():continue
 print(f)
 parts.extend(difflib.unified_diff(b.read_text().splitlines(True) if b.exists() else [],p.read_text().splitlines(True),fromfile='a/'+str(f) if b.exists() else '/dev/null',tofile='b/'+str(f)))
Path('foxfire-s034.patch').write_text(''.join(parts))

