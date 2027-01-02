from common import *
def more(go,engine,phase,mode,event,deadline):
 for arm,e in [('new',engine),('og',B)]:
  if deadline-time.monotonic()<750:return
  phase(arm+'-mega-tickets',lambda o:['independent.py',o,e,'large'],mode if e!=B else '',720)
