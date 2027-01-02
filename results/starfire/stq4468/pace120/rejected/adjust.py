from pathlib import Path
s=Path('../latency120/controlled.py').read_text()
s=s.replace('tokens=[])','tokens=[],bursts=[])').replace("            r['tokens'].extend", "            r['bursts'].append([now,len(msg)-2])\n            r['tokens'].extend")
s=s.replace('assert arm=="adaptive"', 'assert arm in ("base","192","512")').replace("adaptive = arm=='adaptive'",'adaptive = True')
s=s.replace(" if adaptive else 'long/gather120/tile4Limit/bin/basalt'", " if arm=='base' else 'long/pace120/bin/basalt'")
s=s.replace('env=dict(os.environ,','env=dict(os.environ,STARFIRE_PACE_ROWS=arm,')
s=s.replace("([16,14,12,8] if reverse else [8,12,14,16])","[16]").replace("(['priority','fifo'] if reverse else ['fifo','priority'])","['priority']")
Path('controlled.py').write_text(s)
s=Path('../latency120/validate.py').read_text()
s=s[:s.index('def validate')] + '''arms=['base','192','512','512','192','base']
def validate(root):
    for order,arm in enumerate(arms):
        path=root/f'{order}-{arm}'
        lines=iter((path/'messages').read_text().splitlines())
        startup=[]
        for line in lines:
            startup.append(line)
            if line.startswith('READY '):break
        assert any('continuous=1' in s and 'batch_slots=16' in s for s in startup)
        assert any('spill_experts=0 spill_total=10240' in s for s in startup)
        row,=map(json.loads,(path/'results.jsonl').read_text().splitlines())
        check(row)
        assert (row['clients'],row['mode'])==(16,'priority')
        for n in [64,96]:parse(lines,16,n,None)
        parse(lines,16,256,row['requests'])
        assert all(s.startswith('INFO') or not s for s in lines)
        hits=[int(l.split()[-1]) for l in (path/'engine.log').read_text().splitlines() if l.startswith('STARFIRE paced ')]
        assert set(hits)=={'base':set(),'192':{131},'512':{131,424}}[arm],(arm,hits)
        print(path.name,'exact, folds',hits.count(131),hits.count(424))
''' +s[s.index('def parse'):]
s=s.replace('    pending=list(range(c))','    chunks={i:[] for i in range(c)}\n    pending=list(range(c))').replace("elif op=='T':active", "elif op=='T':chunks[pending[0]].append(len(msg)-1);active").replace("elif op=='BT':active", "elif op=='BT':chunks[int(msg[1])].append(len(msg)-2);active")
s=s.replace("                r=records[done]", """                r=records[done]
                times,sizes=zip(*r['bursts'])
                assert chunks[slot]==list(sizes) and times[0]==r['first'] and list(times)==sorted(times) and times[-1]<=r['end']""").replace('                active[slot]=[]','                active[slot]=[]\n                chunks[slot]=[]')
Path('validate.py').write_text(s)
