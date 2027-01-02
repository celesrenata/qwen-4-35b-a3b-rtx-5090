"""Offline checks of the archived primary and diagnostic reports."""
import json,subprocess,sys,hashlib
from pathlib import Path
assert __debug__
def load(s):return json.loads(Path(s).read_text())
a,b=load('report.json'),load('intervention/report.json')
for name,expected in [('compare.py',a),('diagnose.py',b)]:
    subprocess.run([sys.executable,'-B',name],check=True,stdout=subprocess.DEVNULL)
    assert load('report.json' if name=='compare.py' else 'intervention/report.json')==expected
for i,(key,item) in enumerate(a.items()):
    p=item['pairs']
    r=p['protected-p28']
    assert r['first_token'] is None and r['changed']==0 and r['same_queries']==r['compared']==10240
    assert b[key]['before']==p['protected-refine']==p['p28-refine']
    assert p['protected-refine']['first_token']==[417,236,321,80,321,395][i]
    assert p['protected-refine']['first_selection']['same_query']
    assert b[key]['restored_through_first']
    assert b[key]["untraced_first_difference_vs_traced"] is None
    assert b[key]['after']['first_token']==[961,None,636,599,816,579][i]
    print(key,'paired results verified')
for path in [Path('.'),Path('intervention')]:
    h=load(path/'after.json')
    assert h['smoke'] and h['ready']['ready'] and h['context']==262144
    assert h['argv_sha256']==load('../trace24/refinement/after.json')['argv_sha256']
    assert 'succeeded attempt' in (path/'queue.txt').read_text()
print('Both jobs and live restoration verified')
h=b['short_history']
assert h['prior_tokens'] and h['prior_sets']
assert h['vs_protected']['first_token']==343 and h['vs_protected']['same_positions']==987
assert h['vs_long_history']['first_selection']['step']==132
print('History comparison verified')
