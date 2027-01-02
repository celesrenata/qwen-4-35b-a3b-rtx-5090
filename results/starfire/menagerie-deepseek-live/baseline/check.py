import json,sys,pathlib
def load(scope):
 return json.loads(pathlib.Path(scope+'.json').read_text())
def accepts(mime):
 p=load("uploads")
 return mime.split('/')[0] in p['families'] and p['enabled'] is True
def attempts(status):
 p=load('retry')
 return p['maxRetries'] if status in p['transient'] else 0
scope=sys.argv[1] if len(sys.argv)>1 else 'all'
if scope in ('all','uploads'):
 assert load('uploads')==dict(enabled=True,families=['audio','video'],queue='playback')
 assert accepts('audio/ogg') and accepts('video/mp4')
 assert not accepts('image/png') and not accepts('text/plain')
 print('PASS uploads: 4 classifications and queue unchanged')
if scope in ('all','retry'):
 assert load('retry')==dict(maxRetries=2,transient=[429,503],backoffMs=250)
 assert attempts(429)==attempts(503)==2
 assert attempts(200)==attempts(400)==attempts(404)==0
 print('PASS retry: 5 statuses and backoff unchanged')
if scope=='all':
 assert [attempts(s) for m,s in [('audio/wav',429),('image/png',503),('video/mp4',503),('audio/ogg',400)] if accepts(m)]==[2,2,0]
 print('PASS integration: mixed upload and retry decisions')
