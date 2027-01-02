from pathlib import Path as P
import subprocess,sys
def add(p):return subprocess.check_output(['nix-store','--add',str(p)],text=True).strip()
label=sys.argv[1]
old=P('../S0.13')
run=P(label);run.mkdir()
def write(name,s):
 p=run/name;p.write_text(s);return add(p)
arm=write("arm.sh",(old/'arm.sh').read_text().replace('s013',label))
verify=write("verify.sh",P("../S0.11/close/verify-only.sh").read_text().replace('s011',label))
job=(old/'job.sh').read_text().replace('s013',label)
engine=P('diagnostic.path').read_text().strip()
job=job.replace('engine=$inc', 'engine='+engine).replace('  exp=""','  exp=sf_stream=${stage##*_}')
job=job.replace('spec_fwd native_fwd native_rev spec_rev native_again spec_again','spec_a_4096 native_a_4096 native_b_5120 spec_b_5120 spec_c_5120 native_c_5120 native_d_4096 spec_d_4096')
log='/var/lib/foxfire/service-home/.cache/basalt/f85fa468a7069528/engine.log'
job=job.replace('  systemd-run --unit=', '  logfile='+log+'\n  begin=$(stat -c%s "$logfile")\n  systemd-run --unit=')
job=job.replace('  echo "captured $leg"', '''  tail -c +$((begin+1)) "$logfile" |grep 'SF ' > "$leg.plan"
  grep -q "SF plan threshold=${stage##*_} " "$leg.plan"
  grep -q 'SF chunk' "$leg.plan"
  echo "captured $leg"''')
job=job.replace('  test "$SECONDS" -lt 540','  test "$SECONDS" -lt 540')
p=write("job.sh",job)
for f in run.glob('*.sh'):subprocess.run(['bash','-n',f],check=True)
print(verify,arm,p)
