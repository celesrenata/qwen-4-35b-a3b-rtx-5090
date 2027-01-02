from common import *
import traceback
e4=['e4_32768_40_25500_0','e4_131072_30_123500_0','e4_32768_80_25500_2000','e4_131072_60_123500_2000','e4_262144_30_250000_2000']
def execute(run,engine,phase,mode,event,deadline):
 def report():
  if Path('report.py').exists():sp.run([sys.executable,'report.py'],timeout=45)
 def go(label,arm,eng,tag=''):
  lim={'conc':3100,'mega-conc':4800,'mega-cancel':2200,'mega-capacity':3300,'capacity':2000,'layer5':2400,'nsys':600}.get(label,1800)
  try:
   r=run(label,arm,eng,lim,tag=tag)
   stage=json.loads(Path('stages.jsonl').read_text().splitlines()[-1])
   if stage['rc']:event('check failure',stage)
   report()
   return r
  except Exception:
   traceback.print_exc()
   return {}
 def pair(label):
  return [go(label,a,e) for a,e in [('og',B),('new',engine)]]
 decision=json.load(open('decision.json'))
 if not decision['corpus_pass']:event('corpus regression or incomplete, diagnostics only')
 for arm,eng in [('og',B)]+([('new',engine)] if engine.name=='enhanced' else []):
  for gate in ['screen','holdout']:
   phase(arm+'-'+gate,lambda o:['needles.py',o,eng,gate],mode if eng!=B else '',1200)
 for name in ['native','spec','smoke',*e4,'d3','d4','vision','corpus16','corpus6-vision','layer5','nsys','capacity','conc','boundary','direct']:
  pair(name)
  if Path('repair.py').exists():
   try:
    import runpy
    runpy.run_path('repair.py')['review'](name,go,engine,phase,mode,event,deadline)
   except Exception:traceback.print_exc()
 event('end standard matrix')
 if Path('extend.py').exists():
  try:
   import extend
   extend.more(go,engine,phase,mode,event,deadline)
  except Exception:traceback.print_exc()
 for arm,eng in [('new',engine),('og',B)]:
  for label in ['mega-capacity','mega-speed','mega-native','mega-conc','mega-cancel']:
   if deadline-time.monotonic()<180:break
   go(label,arm,eng)
 if Path('finish.py').exists():
  import finish
  finish.more(go,engine,phase,mode,event,deadline)
 report()
