from pathlib import Path
s=Path('../FOXFIRE-57/campaign.py').read_text().replace('manifest.json','cases.json').replace('==90','==98')
s=s.replace("for arm in ['on','off']:","for arm in ['on']:")
s=s.replace("env=dict(os.environ,XDG_CACHE_HOME=",'''env=dict(os.environ,FOXFIRE_TOOL_CONTINUATION='1',FF58_MODE=str(Path('mode').resolve()),FF58_TRACE=str(Path('trace.jsonl').resolve()),PYTHONPATH=str(Path('profile').resolve())+':'+os.environ['PYTHONPATH'],XDG_CACHE_HOME=''')
s=s.replace(' gate=threading.Barrier(w)',""" Path('mode').write_text(trial)
 gate=threading.Barrier(w)""")
s=s.replace(" if errors and len(errors)==w and k==4:raise RuntimeError(errors[0])",""" if errors:raise RuntimeError(errors[0])
 trace=list(map(json.loads,open('trace.jsonl')))[-16:]
 assert len(trace)==16 and all(t['mode']==trial for t in trace)
 assert sum(t['held'] for t in trace)==(sum(not c['fmt'] for c in group) if trial.startswith('B') else 0)
 print('trace',trial,'held',sum(t['held'] for t in trace),'second passes',sum(len(t['passes'])>1 for t in trace),'max encode',round(max([d for t in trace for d in t['reencode']] or [0]),3))""")
s=s[:s.index('    for k in (4,64,256):')]+'''    for suite in ('smoke','mixed','tools'):
     k=4 if suite=='smoke' else 256
     items=sorted([c for c in cases if c['k']==k and c['width']==16 and (not c['fmt'] if suite=='tools' else not c['name'].startswith('all-'))],key=lambda c:c['i'])
     assert len(items)==16
     for i,variant in enumerate('AAB' if k==4 else 'AABBABAAB'):
      wave(arm,16,k,items,variant+'-'+suite+'-'+str(i),out,pool)
'''+s[s.index('  finally:\n   p.terminate()'):]
Path('campaign.py').write_text(s)
