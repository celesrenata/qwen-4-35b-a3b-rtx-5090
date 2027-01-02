import pathlib,json,http.client,secrets
o=json.loads((pathlib.Path.home()/'.config/opencode/opencode.jsonc').read_text())['providers']['omniroute']['settings']
assert o['baseURL'].rstrip('/')=='https://omniroute.celestium.life/v1'
c=http.client.HTTPSConnection('omniroute.celestium.life',timeout=45)
nonce='sf-'+secrets.token_hex(6)
body={'model':'vllm/qwen4-35b-a3b','messages':[{'role':'user','content':'Reply with exactly this string and nothing else: '+nonce}],'max_tokens':64,'temperature':0,'stream':False}
c.request('POST','/v1/chat/completions',json.dumps(body),headers={'Authorization':'Bearer '+o['apiKey'],'Content-Type':'application/json'})
r=c.getresponse();print('http',r.status,flush=True)
if r.status!=200:raise SystemExit(1)
j=json.load(r);m=j['choices'][0]['message'];ok=m.get('role')=='assistant' and (m.get('content') or '').strip()==nonce
print('exact',ok,'model',j.get('model'),'finish',j['choices'][0].get('finish_reason'))
raise SystemExit(int(not ok))
