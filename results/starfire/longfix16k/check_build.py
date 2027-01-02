"""Check both exact patch inputs and SM120 instructions after an out-of-tree rebuild."""
import re,sys,hashlib,subprocess
from pathlib import Path
tool,original_shared,original_nv,build=map(Path,sys.argv[1:])
for name,original in [('shared',original_shared),('nv',original_nv)]:
    for file in ['qsa_dec_fused.cu','qsa_dec_fused_body.inc']:
        assert (original/file).read_bytes()==(build/name/file).read_bytes()
    def sass(d):
        b=subprocess.check_output([tool,'--dump-sass',d/'qsa_dec_fused.o'])
        assert b'code for sm_120' in b and len(b)>1000000
        return re.sub(rb'_GLOBAL__N__[0-9a-f]{8}_16_qsa_dec_fused_cu_',b'_GLOBAL__N__ID_16_qsa_dec_fused_cu_',b)
    a,b=sass(original),sass(build/name)
    assert a==b
    print(name,'identical source and normalized SM120 SASS',len(a.splitlines()),hashlib.sha256(a).hexdigest())
