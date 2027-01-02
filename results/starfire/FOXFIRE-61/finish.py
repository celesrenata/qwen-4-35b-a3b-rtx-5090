from common import *
def more(go,engine,phase,mode,event,deadline):
 # The initial candidate profiler collided with port 18596 after OG shutdown.
 # Only use the original worker. Leave both mega ticket budgets plus margin.
 try:
  if (os.environ.get('GPUQ_JOB')=='20261230-024146-foxfire61-overnight'
      and deadline-time.monotonic()>2200 and engine==D/'enhanced'
      and not any((D/'runs').glob('new-nsys-retry*'))
      and 'port 18596 is in use' in (D/'runs/new-nsys/server.out').read_text()
      and not (D/'runs/new-nsys/prof.nsys-rep').exists()):
   import socket
   with socket.socket() as s:
    s.bind(('127.0.0.1',18596))
   event('retry candidate profiler after port collision','new-nsys-retry1')
   go('nsys','new',engine,'-retry1')
 except Exception as exc:
  event('profiler retry unavailable',repr(exc))
 for arm,e in [('new',engine),('og',B)]:
  if deadline-time.monotonic()<750:return
  phase(arm+'-mega-tickets',lambda o:['independent.py',o,e,'large'],mode if e!=B else '',720)
