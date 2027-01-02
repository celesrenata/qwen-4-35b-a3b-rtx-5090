import bench, tempfile, pathlib,sys,subprocess
from release import e4
def check(py,flag,file,*args,**kw):
 if py!=sys.executable:return
 s='''import argparse,runpy,sys
def check(self,*a,**kw):
 orig(self,*a,**kw)
 sys.exit(0)
orig=argparse.ArgumentParser.parse_args
argparse.ArgumentParser.parse_args=check
sys.argv=sys.argv[1:]
runpy.run_path(sys.argv[0],run_name='__main__')'''
 p=subprocess.run([py,'-c',s,str(file),*map(str,args)],capture_output=True,env=kw.get('env'))
 if p.returncode:print(file,p.stderr.decode()[-310:])
bench.run=check
for l in ['native','spec','mega-speed','mega-native','capacity','mega-capacity','smoke','conc','mega-conc','d3','d4','vision',e4[0]]:
 with tempfile.TemporaryDirectory() as o:
  try:bench.main(l,pathlib.Path(o),bench.B,40960)
  except FileNotFoundError:pass
