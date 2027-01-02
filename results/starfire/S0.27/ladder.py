from common21 import tok
import random,json,gzip
rng=random.Random(2701)
def encode(s):return tok.encode(s,parse_special=False)
def serial():return ''.join(rng.choices("abcdef0123456789",k=10))
logs=encode(''.join('event %d: processed object %s from node %d in %d ms, outcome=%s\n'%(i,serial(),i%123,rng.randrange(350),rng.choice(['deferred','ready','ok','done'])) for i in range(16000)))
code=encode(''.join('def test_batch_%d(client):\n    result = client.read("%s", timeout=%d)\n    assert result.code == %d\n\n'%(i,serial(),rng.randrange(40),rng.choice([200,404,409,503])) for i in range(11000)))
cases=[]
for k in [1,4,16,32,64,128,256]:
 for j in range(3):
  p=[logs,code,logs][j]
  token=serial()
  head=encode(['Review this service log. The incident ID is '+token+'. Keep this value for the report.\n','# Python client tests. The shared client has a read(key, timeout) method.\n','Below is a list of service events. Summarize the reliability issues.\n'][j])
  tail=encode(['\nReturn a JSON object with the incident ID from the beginning and the last five events including node, status and latency.\n{"incident_id":"','\n# Implement a Python client with retries, configurable exponential backoff and a timeout budget.\nimport time\n\nclass Client:\n    def __init__(self, transport, retries=3):\n        self.','\nWrite an incident review with recommendations for latency, retry behavior and observability.\n\n## Incident review\n\nThe service'][j])
  n=min(262144,1024*k)
  ids=head+p[:n-len(head)-len(tail)]+tail
  assert len(ids)==n
  cases.append(ids)
with gzip.open('ladder.gz','wt') as f:json.dump(cases,f)
print(list(map(len,cases)))

