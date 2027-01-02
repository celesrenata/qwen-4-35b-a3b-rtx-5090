import json
def read(f):
 with open(f) as fp:return [json.loads(x) for x in fp if x.endswith('\n')]
