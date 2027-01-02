from pathlib import Path
import sys
root=Path(sys.argv[1])
print('| Build | Gate/up calls | Gate/up µs per call | Total gate/up ms | Down calls | Down µs per call |')
print('|---|---:|---:|---:|---:|---:|')
for path in sorted(root.glob('diag*-*')):
    arm=path.name.split('-')[1]
    for d in root.glob('*-'+arm):
        tags=[l for l in (d/'engine.log').read_text().splitlines() if 'STARFIRE GU' in l]
        assert tags==([] if arm=='base' else ['STARFIRE GU '+arm+' gridX=32']),tags
    stream=(path/'kernels').read_text().splitlines()
    assert stream[0]=='# dropped 0'
    calls={}
    for l in stream[1:]:
        if 'exl3_pair_bands_v8_dev_kernel' not in l:continue
        n,t,k=l.split()
        x=int(k.split('_x')[-1])
        assert x not in calls and x in (32,64)
        assert ('ILi4ELb1E' in k)==(arm!='base' and x==32)
        if x==64 or arm=='base':assert '282894c4_15_exl3_pair_w4_cu' in k
        calls[x]=(int(n),int(t))
    (n,t),(m,u)=calls[32],calls[64]
    row_calls=sum(int(l.split()[0]) for l in stream if "exl3_pair_rows_v8_dev_kernel" in l and l.endswith("_x64"))
    assert n+row_calls==m and n>22000 and n%40==0
    print(f'| {path.name} | {n} | {t/n/1000:.3f} | {t/1e6:.2f} | {m} | {u/m/1000:.3f} |')
