import struct
import os,sys,subprocess as sp,time,signal,math,json
from pathlib import Path
test='--test' in sys.argv
unit='foxfire64c16headless-'+('guardtest' if test else 'worker')+'.service'
cg=Path('/sys/fs/cgroup/system.slice')/unit
path=Path.cwd()
def run(*args,**kw):
 return sp.run(args,timeout=kw.pop('timeout',6),**kw)
def events(*args):
 print(time.strftime('%FT%T%z'),*args,flush=True)
def sensors():
 cpu=next(d for d in Path('/sys/class/hwmon').glob('hwmon*') if (d/'name').read_text().strip()=='k10temp')
 vals={f.read_text().strip():int(f.with_name(f.name.replace('label','input')).read_text())/1000 for f in cpu.glob('temp*_label')}
 if not {'Tctl','Tccd1','Tccd2'}<=vals.keys():raise RuntimeError('missing CPU sensor')
 g=run('nvidia-smi','--query-gpu=temperature.gpu,memory.free,power.draw','--format=csv,noheader,nounits',timeout=3,text=True,check=True,capture_output=True).stdout.strip()
 t,free,pwr=map(float,g.split(','))
 if not all(math.isfinite(v) and 0<v<150 for v in [*vals.values(),t]):raise ValueError('invalid sensor')
 mem=int(next(l for l in Path('/proc/meminfo').read_text().splitlines() if l.startswith('MemAvailable:')).split()[1])//1024
 return max(max(vals.values()),t),[vals['Tctl'],vals['Tccd1'],vals['Tccd2'],t,free,pwr,mem]
def transition(hot,until,now):
 if hot>90 and now>=until:return now+300
 return until
def stop(*args):raise SystemExit(2)
def freeze(flag):
 (cg/'cgroup.freeze').write_text(str(int(flag)))
 for i in range(60):
  if 'frozen '+str(int(flag)) in (cg/'cgroup.events').read_text():return
  time.sleep(.05)
 raise RuntimeError('freezer did not settle')
if __name__=='__main__':
 assert transition(90,0,0)==0 and transition(90.01,0,7)==307 and transition(91,307,305)==307 and transition(91,307,307)==607
 if not test and run('systemctl','is-active','--quiet','foxfire-qwen4').returncode==0:raise SystemExit('service active')
 assert not cg.exists()
 signal.signal(signal.SIGTERM,stop)
 signal.signal(signal.SIGINT,stop)
 pause_path=path/('test-pause.bin' if test else 'pause.bin')
 pause=open(pause_path,'xb',buffering=0)
 pause.write(struct.pack('<d',0.0))
 os.fchmod(pause.fileno(),0o644)
 cumulative=0.0
 start=time.monotonic(); until=0; frozen=False; child=None
 dest='test-' if test else ''
 with open(dest+'health.csv','x',buffering=1) as tel:
  tel.write('epoch,Tctl,Tccd1,Tccd2,GPU,freeMiB,watts,availableMiB,frozen\n')
  try:
   while True:
    now=time.monotonic()
    if child and child.poll() is not None:
     events('exit',child.returncode);sys.exit(child.returncode)
    hot,vals=sensors()
    tel.write(','.join(map(str,[time.time(),*vals,int(frozen)]))+'\n')
    if test and hot>90:raise RuntimeError('unsafe preflight')
    if not test and ((path/'STOP').exists() or now-start>23800 or vals[-1]<3072 or vals[4]<512):
     raise SystemExit('memory, deadline or stop guard')
    if test and child and (cg/'cgroup.freeze').exists() and not until:hot=91
    if hot>90 and now>=until:
     if child and not frozen:
      freeze(True);frozen=True;freeze_start=time.monotonic()
     until=transition(hot,until,time.monotonic())
     events('cooldown',hot,'seconds',300,'frozen',frozen)
     if test:
      assert frozen and until-time.monotonic()>299
      time.sleep(1);until=time.monotonic()
    elif now>=until and hot<=90:
     if frozen:
      cumulative+=time.monotonic()-freeze_start
      if os.pwrite(pause.fileno(),struct.pack('<d',cumulative),0)!=8:raise OSError('pause clock write failed')
      freeze(False);frozen=False;events('resume',hot,'paused_total',cumulative)
     if not child:
      args=['systemd-run','--wait','--quiet','--collect','--pipe','--unit='+unit,'--uid=celes','-p','SupplementaryGroups=978','-p','WorkingDirectory='+str(path),'-p','KillMode=control-group','-p','TimeoutStopSec=12s','-p','RuntimeMaxSec=23900s','--setenv=HOME=/home/celes','--setenv=PATH=/run/current-system/sw/bin:/etc/profiles/per-user/celes/bin','--setenv=FF64_PAUSE_FILE='+str(pause_path),'--setenv=GUARD_PID='+str(os.getpid()),'--setenv=GPUQ_JOB='+os.getenv('GPUQ_JOB','ff61test'),'/run/current-system/sw/bin/bash']
      child=sp.Popen(args+(['-c','sleep 4'] if test else ['worker.sh']),stdin=sp.DEVNULL)
      events('start',unit)
    time.sleep(.45)
  finally:
   if child and child.poll() is None:
    if cg.exists() and (cg/'cgroup.kill').exists():
     try:(cg/'cgroup.kill').write_text('1')
     except OSError:pass
    run('systemctl','stop',unit,timeout=20)
