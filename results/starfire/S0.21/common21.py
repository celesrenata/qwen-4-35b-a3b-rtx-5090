from serve.server import tokenizer_of
from serve.models.qwen4 import Qwen4Template
import sys,base64,json,gzip
tok=tokenizer_of({k:base64.b64decode(v) for k,v in json.load(sys.stdin).items()})
tpl=Qwen4Template()
def encode(b):
 text,p,c=tpl.render_spans(**b)
 return tok.encode(text,parse_special=True,plain=p,cuts=c)
