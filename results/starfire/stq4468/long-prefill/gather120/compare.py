import sys,json,re
from collections import Counter
from pathlib import Path
from statistics import mean

def stage(n):
    if "stq_fused_gate" in n:return "Gate/up"
    if "stq_fused_down" in n:return "Down"
    if "stq_gate16" in n: return "Gate/up"
    m=re.search('stq_moe_ws[0-9]+_kernelILb([01])',n)
    if m: return 'Down' if m[1]=='1' else 'Gate/up'
    for key,label in [('tma6kernelILb1','Gate/up'),('tma6kernelILb0','Down'),('stq_moe_in_kernel','Input'),('stq_moe_out_kernel','Output'),('stq_moe_swiglu','Intermediate'),('moe_combine','Combine and HC read'),('hc_read_kernel','Combine and HC read'),('stq_moe_write','Planning'),('i8_gemm_cu','INT8 GEMM'),('qsa_prompt_union','QSA union')]:
        if key in n: return label
    if 'moe_fp4_cu' in n:
        if 'quantize_bf16' in n:return 'Intermediate'
        if 'quantize_kernel' in n:return 'Input'
        if 'plan_blocks' in n:return 'Planning'
        raise ValueError(n)
    return 'Other'
def read(p):
    doc=json.loads((p/'result.json').read_text())
    r,=doc['results']
    assert r['prompt_tokens']==66617 and r['reused_tokens']==0
    assert doc['engine_info']['kv']=='nvfp4' and doc['engine_info']['expert_slots']=='10240'
    d=Counter()
    lines=(p/'kernels.txt').read_text().splitlines()
    assert lines[0]=='# dropped 0'
    for line in lines[1:]:
        calls,ns,name=line.split(maxsplit=2)
        k=stage(name)
        d[k]+=int(ns)/1e6
        if k=='Gate/up': d['Gate launches']+=int(calls)
    d['Busy']=int((p/'kernels.txt.busy').read_text())/1e6
    d['Prompt']=r['prompt_ms']
    return d
if __name__=='__main__':
    root=Path(sys.argv[1])
    pairs=[[read(root/f'profile-{i}-{arm}') for i in (1,2)] for arm in ('nvfp4','opt')]
    print('| Stage | NVFP4 | Optimized 4096 | Difference |\n|---|---:|---:|---:|')
    for key in ['Gate/up','Down','Input','Intermediate','Output','Planning','Combine and HC read','INT8 GEMM','QSA union','Other','Busy','Prompt','Gate launches']:
        x,y=[mean(d[key] for d in pair) for pair in pairs]
        print(f'| {key} | {x:.2f} | {y:.2f} | {y-x:+.2f} |')
