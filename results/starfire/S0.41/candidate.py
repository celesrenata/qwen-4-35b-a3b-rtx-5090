from pathlib import Path
import difflib,shlex,json,subprocess,os,tempfile,shutil
w=Path('/tmp/sf39-celes')
rel='src/models/qwen4exp/kernels/kv_stream.cu'
base=(w/'kv_stream.cu.orig').read_text()
assert base.count('        m.slot_ref[sl] = 1;')==2
old='\n        m.slot_ref[sl] = 1;'
assert base.count(old)==1
new=base.replace(old,'\n        m.slot_ref[sl] = 0; // S0.41: only a later hit earns a second chance.')
assert new.count('m.slot_ref[sl] = 1;')==1
Path('reuse.patch').write_text(''.join(difflib.unified_diff(base.splitlines(True),new.splitlines(True),'a/'+rel,'b/'+rel)))
cmd,=[x['command'] for x in json.load(open(w/'obj/compile_commands.json')) if x['file']==str(w/'engine'/rel)]
args=shlex.split(cmd)
with tempfile.TemporaryDirectory() as temp:
 tree=Path(temp)/'engine'
 shutil.copytree(w/'engine',tree,symlinks=True)
 src=tree/rel
 assert not src.is_symlink()
 src.write_text(new)
 args[args.index('-c')+1]=str(src)
 args[args.index('-o')+1]=str(Path(temp)/'kernel.o')
 subprocess.run(args,check=True,cwd=temp)
 print('compiled SM120 object',Path(temp,'kernel.o').stat().st_size)
 subprocess.run([w/'obj/qwen4exp_kv_stream_refusal_test'],check=True)
