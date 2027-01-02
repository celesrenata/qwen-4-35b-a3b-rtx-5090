import json,shlex,subprocess
from pathlib import Path
a=next(c for c in json.load(open('obj/compile_commands.json')) if c['file'].endswith('/qwen4exp/decode/dflash2.cpp'))
args=shlex.split(a['command'].replace('/engine/include','/ports/include'))
args[args.index('-o')+1]=str(Path('bounded.o').resolve())
args[-1]=str(Path('bounded/src/models/qwen4exp/decode/dflash2.cpp').resolve())
subprocess.run(args,cwd=a['directory'],check=True)
