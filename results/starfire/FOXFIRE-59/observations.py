import json
from pathlib import Path
def read(f):
 old=[json.loads(x) for x in open('attempt1/'+f)]
 keep=[r for r in old if '-low-' in r.get('mode',r.get('trial'))]
 assert len(keep)==532
 path=Path(f)
 if path.exists():
  with open(path) as fp:keep+=[json.loads(line) for line in fp if line.endswith('\n')]
 return keep
