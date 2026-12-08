import sys, json, glob, random, pathlib, importlib.util
UP="/nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2"
sys.path.insert(0, UP+"/tools")
from model_file import ModelFile
from tokenizer import Tokenizer
K="/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt"
meta=json.loads(ModelFile(K).read("meta"))
tok=Tokenizer.from_metadata(meta["gguf_kv"])
spec=importlib.util.spec_from_file_location("encoding_qwen4","/var/lib/foxfire/checkpoint/qwen4/encoding_qwen4.py")
m=importlib.util.module_from_spec(spec); sys.modules["encoding_qwen4"]=m; spec.loader.exec_module(m)
class Seg:
    def tokenize_segment(self,text,allow_special=False): return tok.encode(text,parse_special=allow_special)
enc=m.Qwen4ChatEncoder(Seg())
def chat(msgs,tools=None): return enc.render_tokens(msgs,tools,add_generation_prompt=True,enable_thinking=False,reasoning_effort=None)
R="/var/lib/foxfire/repo"
docs=sorted(glob.glob(R+"/docs/*.md")); code=sorted(glob.glob(R+"/tools/wildfire/*.py"))
random.seed(7)
def text_stream(files,n,skip):
    t=""
    for f in files[skip:]:
        t+=pathlib.Path(f).read_text(errors="ignore")+"\n\n"
        ids=tok.encode(t,parse_special=False)
        if len(ids)>=n+64: return ids[:n]
    raise SystemExit("short")
out={"tf":{},"retrieval":{},"tools":{},"coding":{}}
for i in range(3):
    out["tf"][f"prose{i}"]=text_stream(docs,2048,i*15)
    out["tf"][f"code{i}"]=text_stream(code,2048,i*20)
# retrieval
hay_text="".join(pathlib.Path(f).read_text(errors="ignore")+"\n\n" for f in docs[:60])
def hay(ntok):
    ids=tok.encode(hay_text,parse_special=False)[:ntok]; return tok.decode(ids)
for ntok in (8000,16000):
    h=hay(ntok); L=len(h); keys={}
    for j,(frac,name) in enumerate([(0.1,"alpha"),(0.5,"bravo"),(0.9,"charlie")]):
        v=str(random.randint(100000,999999)); keys[name]=v
        p=int(L*frac); p=h.rfind("\n",0,p)+1
        h=h[:p]+f"NOTE: the access code for vault {name} is {v}.\n"+h[p:]; L=len(h)
    q="Below is a long document.\n\n"+h+"\n\nWhat are the access codes for vaults alpha, bravo and charlie? Answer in the form alpha=N, bravo=N, charlie=N."
    ids=chat([{"role":"user","content":q}])
    out["retrieval"][f"hay{ntok}"]={"ids":ids,"keys":keys}
TOOLS=[{"type":"function","function":{"name":"get_weather","description":"Current weather for a city","parameters":{"type":"object","properties":{"city":{"type":"string"},"unit":{"type":"string","enum":["c","f"]}},"required":["city"]}}},
{"type":"function","function":{"name":"search_files","description":"Search files in a repository by regex","parameters":{"type":"object","properties":{"pattern":{"type":"string"},"path":{"type":"string"}},"required":["pattern"]}}},
{"type":"function","function":{"name":"run_tests","description":"Run a test suite","parameters":{"type":"object","properties":{"target":{"type":"string"}},"required":["target"]}}}]
cases=[("What is the weather in Lisbon in celsius? Use the tool.","get_weather","Lisbon"),
("Find every occurrence of the regex TODO\\(\\w+\\) under src/ using a tool.","search_files","TODO"),
("Please run the test suite for tests/test_parser.py.","run_tests","test_parser"),
("Is it hot in Tokyo right now? Check with the tool, fahrenheit please.","get_weather","Tokyo"),
("grep for 'def main' in the tools directory.","search_files","def main"),
("Run the tests in tests/integration.","run_tests","integration")]
for i,(q,fn,must) in enumerate(cases):
    out["tools"][f"t{i}"]={"ids":chat([{"role":"user","content":q}],TOOLS),"fn":fn,"must":must}
probs=[("is_palindrome(s)","returns True if s is a palindrome ignoring case and non-alphanumeric characters","assert is_palindrome('A man, a plan, a canal: Panama') and not is_palindrome('abc') and is_palindrome('')"),
("merge_intervals(iv)","takes a list of [start,end] lists and returns merged overlapping intervals sorted by start","assert merge_intervals([[1,3],[2,6],[8,10],[15,18]])==[[1,6],[8,10],[15,18]] and merge_intervals([[1,4],[4,5]])==[[1,5]] and merge_intervals([])==[]"),
("roman_to_int(s)","converts a Roman numeral string to an integer","assert roman_to_int('MCMXCIV')==1994 and roman_to_int('IX')==9 and roman_to_int('LVIII')==58"),
("lru_cache_sim(cap, ops)","simulates an LRU cache of capacity cap; ops is a list of ('put',k,v) or ('get',k); returns the list of results of the get operations (-1 on miss)","assert lru_cache_sim(2,[('put',1,1),('put',2,2),('get',1),('put',3,3),('get',2),('put',4,4),('get',1),('get',3),('get',4)])==[1,-1,-1,3,4]"),
("topo_sort(n, edges)","returns a topological order (list) of nodes 0..n-1 given directed edges (a,b) meaning a before b, choosing the smallest available node first each step; returns [] if there is a cycle","assert topo_sort(4,[(0,1),(0,2),(1,3),(2,3)])==[0,1,2,3] and topo_sort(2,[(0,1),(1,0)])==[] and topo_sort(3,[(2,0)])==[1,2,0]"),
("edit_distance(a, b)","returns the Levenshtein distance between strings a and b","assert edit_distance('kitten','sitting')==3 and edit_distance('','abc')==3 and edit_distance('abc','abc')==0")]
for i,(sig,desc,test) in enumerate(probs):
    q=f"Write a Python function `{sig}` that {desc}. Reply with only one ```python code block containing the function."
    out["coding"][f"c{i}"]={"ids":chat([{"role":"user","content":q}]),"test":test,"fn":sig.split("(")[0]}
json.dump(out,open("/var/lib/foxfire/afterburner-s3/data/prompts.json","w"))
print({k:{n:len(v if isinstance(v,list) else v["ids"]) for n,v in d.items()} for k,d in out.items()})
