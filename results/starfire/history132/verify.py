"""Replay the reports on CPU and check service restoration and frozen input provenance."""
from report import *
import subprocess
assert __debug__
saved=load('report.json')
main()
assert saved==load('report.json')
subprocess.run([sys.executable,'-B','counterfactual.py'],check=True)
p=saved['pairs']
for m in ('protected','p28'):
    d=p[m+'_long-'+m+'_short']
    assert d['first_token']==343 and d['first_selection']['step']==308
    assert d['changed']==107 and d['step132_scores_changed']==0
for mode in ['short','long']:
    d=p['protected_'+mode+'-p28_'+mode]
    assert d['same_positions']==1024 and d['changed']==0
    assert p['protected_'+mode+'-uniform_'+mode]['first_token']==19
    assert p['p28_'+mode+'-uniform_'+mode]['first_token']==19
for m in ('uniform','reset'):
    d=p[m+'_long-'+m+'_short']
    assert d['changed']==0 and d['same_positions']==1024 and d['identical_queries']==10240
assert p['reset_long-reset_short']['first_different_window'] is None
assert p['uniform_long-uniform_short']['first_different_window'] is not None
d=p['refine_long-refine_short']
assert d['first_selection']['step']==132 and d['first_token']==236 and d['step132_scores_changed']==1
assert len({saved['attempts'][a+'_'+b][-1]['query'] for a in ['protected','p28','refine'] for b in ['long','short']})==1
for name,events in saved['attempts'].items():
    assert events[-1]['scores']==events[-1]['replay'],name
for path in [Path('.'),Path('fix')]:
    assert 'succeeded attempt' in (path/'queue.txt').read_text()
    assert hashlib.sha256((path/'trace.py').read_bytes()).hexdigest() in (path/('hist.lock' if path==Path('.') else 'fix.lock')).read_text()
    import lzma
    assert hashlib.sha256(lzma.decompress(Path('../continuations1024/prompts.json.xz').read_bytes())).hexdigest() in (path/('hist.lock' if path==Path('.') else 'fix.lock')).read_text()
h=load('fix/after.json')
assert h['smoke'] and h['ready']['ready'] and h['context']==262144 and h['argv_sha256']==load('../continuations1024/intervention/after.json')['argv_sha256']
print('Verified the paired traces, key substitution, inputs and live restoration.')
for mode in ('long','short'):
    for left,right,count in [('exact','packed',0),('uniform','exact',466),('uniform','packed',466)]:
        r=p[left+'_'+mode+'-'+right+'_'+mode]
        assert r['same_positions']==1024 and r['changed']==count
