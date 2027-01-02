from pathlib import Path
s=Path('../FOXFIRE-58/campaign.py').read_text().replace('def prepare(c,arm):','def prepare(c,arm,trial):').replace(' b=json.loads(raw)',' b=json.loads(raw)\n b["reasoning_effort"]=trial.split("-")[1]').replace('prepare(c,arm) for','prepare(c,arm,trial) for').replace('[-16:]','[-w:]').replace('len(trace)==16','len(trace)==w').replace("if trial.startswith('B')","if trial.startswith(('B','C')) and '-off-' not in trial").replace("FOXFIRE_TOOL_CONTINUATION='1',","FOXFIRE_TOOL_CONTINUATION='1',FOXFIRE_MIXED_JSON='1',")
s=s[:s.index('    for suite in')]+'''    cs={c['name']:c for c in cases}
    for trial,names in json.load(open('plan.json')):
     wave(arm,len(names),int(trial.split('-')[2]),[cs[n] for n in names],trial,out,pool)
'''+s[s.index('  finally:\n   p.terminate()'):]
s=s.replace('assert sum(t[\'held\'] for t in trace)==','expected_holds=')
Path('campaign.py').write_text(s)
