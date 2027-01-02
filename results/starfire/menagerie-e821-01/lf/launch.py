"""Isolated STARFIRE trace hook. No changes to the checkout or production server."""
import runpy,sys,json,os
from pathlib import Path
sys.path.insert(0,os.getcwd())
import serve
import serve
serve.__path__.insert(0,str(Path(__file__).resolve().parent/"candidate/serve"))
import serve.models
serve.models.__path__.append(str(Path(serve.__file__).parent/'models'))
from serve.models import qwen4
assert hasattr(qwen4, "_wire_tool")
source=Path('serve/service.py')
s=source.read_text()
marker='raw_ids=raw_ids if DEBUG else None)'
assert s.count(marker)==1
s=s.replace(marker,'raw_ids=raw_ids if DEBUG else None)\n                    _trace(self,raw_ids)')
def trace(self,ids):
 with open(os.environ['TRACE_FILE'],'a') as f:
  print(json.dumps(dict(ids=ids,raw=self.tok.decode(ids))),file=f)
import types
m=types.ModuleType('serve.service')
m.__file__=str(source.resolve())
m.__package__='serve'
sys.modules[m.__name__]=serve.service=m
m._trace=trace
exec(compile(s,m.__file__,'exec'),m.__dict__)
runpy.run_module('serve.server',run_name='__main__')
