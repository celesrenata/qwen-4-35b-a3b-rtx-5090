from pathlib import Path
import subprocess,tempfile,shutil
base=Path('../S0.14/base')
with tempfile.TemporaryDirectory(dir='.') as d:
 files=['include/basalt/kernels/dense_ops.hpp','src/kernels/cuda/dense_ops.cu','src/models/qwen4exp/decode/dflash2.cpp']
 for name in files:
  f=Path(d)/name
  f.parent.mkdir(exist_ok=True,parents=True)
  shutil.copyfile(base/name,f)
 subprocess.run(['patch','-p1','--batch','--fuzz=0','-d',d],input=Path('patches/dflash-only.patch').read_bytes(),check=True)
 for f in files:
  assert (Path(d)/f).read_bytes()==(Path('engine')/f).read_bytes()
 for f in ['src/models/qwen4exp/kernels/hc_fused.cu','src/models/qwen4exp/prefill/run.cpp','src/models/qwen4exp/prefill/routing.cpp','src/models/qwen4exp/load/qfn_run.cpp','src/models/qwen4exp/prefill/stream_copy.hpp']:
  assert (base/f).read_bytes()==(Path('engine')/f).read_bytes()
 print('Exact isolated source match and unchanged HC, routing and planner')
