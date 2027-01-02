import http.client,json,secrets,time,socket,pathlib
HOST='omniroute.celestium.life'
MODEL='qwen4-35b-a3b'
def ask(route,msg,tools):
 headers={'Content-Type':'application/json','Accept':'text/event-stream','Cache-Control':'no-cache','X-OmniRoute-Cache-No-Store':'true','X-Request-ID':'e821-'+secrets.token_hex(10)}
 model=MODEL
 if route=='direct':c=http.client.HTTPConnection('127.0.0.1',18081,timeout=4)
 else:
  conf=json.loads((pathlib.Path.home()/'.config/Code/User/omniroute-zoo-profiles.json').read_text())['providerProfiles']['apiConfigs']['OmniRoute-Hybrid-Code']
  assert conf['openAiBaseUrl'].rstrip('/')=='https://'+HOST+'/v1' and conf['openAiModelId']=='hybrid/code'
  model=conf['openAiModelId'] if route=='hybrid' else 'vllm/'+MODEL
  headers['Authorization']='Bearer '+conf['openAiApiKey']
  c=http.client.HTTPSConnection(HOST,timeout=4)
  c._create_connection=lambda addr,*args,**kw:socket.create_connection(('10.1.1.13',443),*args,**kw)
 body=dict(model=model,temperature=0,stream=True,max_tokens=1536,reasoning_effort='none',tools=tools,tool_choice='auto',messages=msg)
 start=time.monotonic()
 o=dict(route=route,model=model,models=[],calls=[],done=False,content='')
 try:
  c.connect();o['connect']=time.monotonic()-start;c.sock.settimeout(30)
  c.request('POST','/v1/chat/completions',json.dumps(body),headers);res=c.getresponse();o['http']=res.status
  if res.status!=200:raise ValueError('HTTP'+str(res.status))
  calls={}
  for line in res:
   if not line.startswith(b'data:'):continue
   if line[5:].strip()==b'[DONE]':o['done']=True;break
   j=json.loads(line[5:])
   if j.get('model') and j['model'] not in o['models']:o['models'].append(j['model'])
   for v in j.get('choices',[]):
    d=v.get('delta',{})
    if v.get('finish_reason'):o['finish']=v['finish_reason']
    if d.get('content') or d.get('tool_calls'):o.setdefault('ttft',time.monotonic()-start)
    o['content']+=d.get('content') or ''
    for f in d.get('tool_calls',[]):
     z=calls.setdefault(f.get('index',0),dict(id='',name='',arguments='',chunks=[]))
     if f.get('id'):z['id']=f['id']
     fn=f.get('function',{})
     z['name']+=fn.get('name') or ''
     if fn.get('arguments'):z['chunks'].append(fn['arguments']);z['arguments']+=fn['arguments']
  o['calls']=list(calls.values())
  if o['models']!=[MODEL]:o['error']='unattributed'
  elif not o['done']:o['error']='incomplete'
 except Exception as e:o['error']=type(e).__name__
 finally:c.close();o['seconds']=time.monotonic()-start
 return o
if __name__=='__main__':
 tools=json.loads(pathlib.Path('../live/screen1/config.json').read_text())['tools']
 for route in ['direct','hybrid']:
  r=ask(route,[dict(role='user',content='Test fixture '+secrets.token_hex(6)+'. Read main.py now with read_file.')],tools)
  print({k:v for k,v in r.items() if k!='content'})
