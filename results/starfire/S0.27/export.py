import difflib
from pathlib import Path
base=Path('../S0.14/base')
test=Path('/tmp/sf27-celes/engine')
parts=[]
for p in sorted(list((test/'src').rglob('*'))+[test/'include/basalt/models/qwen4exp/decode/verify.hpp']):
 if not p.is_file() or p.suffix not in ('.cpp','.hpp'):continue
 f=p.relative_to(test);b=base/f
 if b.exists() and b.read_bytes()==p.read_bytes():continue
 assert 'spine.hpp' in p.read_text() or 'spine_order' in p.read_text() or 'spine::' in p.read_text() or p.name=='spine.hpp' or p.name=='flags.cpp',f
 print(f)
 parts.extend(difflib.unified_diff(b.read_text().splitlines(True) if b.exists() else [],p.read_text().splitlines(True),fromfile='a/'+str(f) if b.exists() else '/dev/null',tofile='b/'+str(f)))
Path('basalt-dspine2.patch').write_text(''.join(parts))
