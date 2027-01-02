import re,sys
for name in sys.argv[1:]:
 print(name,'streams,slot0_verify_ms,slot0_window_ms,gate_up_ms,down_ms,total_gpu_ms,share_pct')
 cs=iter([1,4,8,16])
 stages=[]
 for l in open(name+'.log'):
  if 'GPU stages' in l:
   def group(field):return sum(map(float,re.findall(field+r' ([0-9.]+)',l)))
   stages.append([group('gate_up'),group('VRAM hits'),group('total')])
  if 'decode timing:' in l and 'slot 0,' in l:
   m=re.search(r'([0-9.]+) ms/window: shared verify ([0-9.]+)',l)
   if not m:continue
   row=[next(cs),m[2],m[1]]
   if len(stages)>1:
    # Drop first possibly mixed report, average remaining equal 16-window groups
    gu,d,t=[sum(x)/len(x) for x in zip(*stages[1:])]
    row.extend(round(v,3) for v in (gu,d,t,100*(gu+d)/t))
   print(*row,sep=',')
   stages=[]
