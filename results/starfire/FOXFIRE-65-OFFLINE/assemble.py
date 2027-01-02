from pathlib import Path
p=Path('../FOXFIRE-64-C16-HEADLESS')
def edit(name,changes):
 s=Path(name).read_text()
 for a,b in changes:
  assert a in s,a
  s=s.replace(a,b)
 Path(name).write_text(s)
edit('slot_trace.py',[('class TracedSlots', '''import itertools
_local=threading.local()
_ids=itertools.count(1)
def begin_request():
    _local.identity=next(_ids)
    _local.entered=time.monotonic_ns()

class TracedSlots'''),('owner=threading.get_ident()','owner=_local.identity if value else None'),('self.owners[i]=owner','self.owners[i]=(owner,_local.entered)'),('else: owner=self.owners.pop(i)','owner,entered=self.owners[i] if value else self.owners.pop(i)'),('owner,sum(self)','owner,sum(self),entered'),('owner,count)','owner,count,entered)'),('distinct_threads','distinct_requests'),('extra_thread_after_release','extra_request_after_release'),('ok=slots==n','first_release=None; first_full=None; waited=False; reentries=0\n    ok=slots==n'),('if owner in active.values(): ok=False','''if owner in active.values() or entered>stamp or entered<begin: ok=False
            if owner in owners: reentries+=1
            if first_release and entered<=first_release and owner not in owners and len(owners)>=n: waited=True'''),('if peak==n: released=True','''if peak==n:
                released=True
                if first_release is None: first_release=stamp'''),('peak=max(peak,len(active))','''peak=max(peak,len(active))
        if peak==n and first_full is None: first_full=stamp'''),('and reused and len','and reused and waited and len'),('peak=peak, distinct_requests','peak=peak, arrived_before_release=waited, reentries=reentries, distinct_requests')])
edit('verify.py',[('def work(i):','def work(i):\n            module.begin_request()')])
edit('prepare.py',[("    shutil.copyfile('slot_trace.py',p/'engine/slot_trace.py')",'''    shutil.copyfile('slot_trace.py',p/'engine/slot_trace.py')
    service=(source/p/'service.py').read_text()
    marker='        if live is not None:\\n            live.thinking = bool(thinking)'
    (p/'service.py').write_text(replace(service,marker,'        from .engine.slot_trace import begin_request\\n        begin_request()\\n'+marker))''')])
for name in ['job.sh','guard.py','restore.sh','report.py','bench.py','controller.py']:
 s=(p/name).read_text().replace('FOXFIRE-64-C16-HEADLESS','FOXFIRE-65-OFFLINE').replace('foxfire64c16headless','foxfire65').replace('23800 or vals','840 or vals').replace('23900s','860s')
 Path(name).write_text(s)
edit('restore.sh',[('python3 verify.py','"$py" -B verify_service.py'),('  python3 report.py','  "$py" -B report.py || echo report_failed')])
edit('bench.py',[("  with server(out,engine,res=res):\n   script(D/'direct.py'", "  os.environ['FF_SLOT_TRACE']=str(out/'slots.jsonl')\n  with server(out,engine,res=res):\n   script(D/'direct.py'"),(" elif label=='layer5':","   script('grade_candidate.py','grade',out/f'tool-KV-rep{rep}.jsonl','--corpus','inputs/critical','--out',out/f'candidate{rep}.json')\n elif label=='layer5':")])
c=Path('controller.py')
s=c.read_text().split('def accepted(')[0].replace('start+23100','start+810').replace("'foxfire64' not","'foxfire65' not")
c.write_text(s+'''
errors=[]
for arm,key in [('raw','direct'),('new','direct'),('shared','d4')]:
 eng=D/('enhanced' if arm=='new' else 'raw')
 remaining=int(deadline-time.monotonic()-15)
 if remaining<60:raise SystemExit('deadline')
 out=phase(arm+'-'+key,lambda out:['bench.py',key,out,eng,40960],'compact' if arm=='new' else '',remaining)
 stage=json.loads(Path('stages.jsonl').read_text().splitlines()[-1])
 if stage['rc']:errors.append(stage['label'])
 sp.run([sys.executable,'-B','report.py'],timeout=12)
event('completed','failed harnesses',errors)
if errors:raise SystemExit(1)
''')
edit('report.py',[('checks boot_gate','checks admission boot_gate'),(' rows.append(dict(label=d.name,metrics=s))',''' if d.name=='shared-d4':
  for label in ['grade1','candidate1','grade2','candidate2']:
   scores=next(iter(read(d/(label+'.json')).values()),{})
   s[label]=[sum(x['success'] for x in scores.values()),len(scores)]
 rows.append(dict(label=d.name,metrics=s))'''),("str(x['metrics'])[:220]","str(x['metrics'])")])
