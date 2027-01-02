import runpy,sys,io,json,urllib.request
def mock(req,timeout):
    if req.data is None:return io.BytesIO(json.dumps(dict(engine=dict(max_context=32768,spec=8,kv='nvfp4',batch_slots=c))).encode())
    msg=json.loads(req.data)['messages'][0]['content']
    n=next((t['size'] for t in tasks if msg.endswith(t["text"])),40)
    return io.BytesIO(b'data: {"choices":[{"delta":{"content":"abc"}}]}\n'*32 +b'data: '+ json.dumps(dict(choices=[dict(finish_reason="length")],usage=dict(completion_tokens=32,prompt_tokens=n))).encode()+b'\ndata: [DONE]\n')
tasks=json.load(open('tasks.json'))
urllib.request.urlopen=mock
for c in (1,4):
    sys.argv=['perf-repeat.py',str(c),'mock','tasks.json']
    runpy.run_path('perf-repeat.py')
