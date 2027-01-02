from common21 import tok
from pathlib import Path
import json
prefix="You are a concise programming assistant. Return just the requested continuation.\n"
out=[]
for j in range(16):
 k=j//4+1
 task=[
  'Continue the following Python sequence, one assignment per line.\n'+''.join(f'buffer[{i}] = source[{i}]\n' for i in range(k*25))+'buffer[',
  'Continue the JSON array with the next 30 items.\n['+','.join('{"id":%d,"enabled":true}'%i for i in range(k*23))+',{"id":',
  'Follow the examples.\n'+''.join('The capital of France is Paris. The capital of Japan is Tokyo.\n' for i in range(k*15))+'The capital of France',
  'Produce Python code for an ordered cache.\n'+''.join(f'# Step {i} must be atomic and release locks on exception.\n' for i in range(k*18))+'from collections import OrderedDict\n\nclass LRUCache:\n    def __init__(self, capacity: int):\n        self.'
 ][j%4]
 ids=tok.encode(prefix+task,parse_special=False)
 assert 128<len(ids)<2000
 out.append(ids)
print(json.dumps(out))
