from pathlib import Path
s=Path('rejected/controlled.py').read_text()
s=s.replace('clock=time.monotonic):','clock=time.monotonic, pace=0):')
s=s.replace('    pending = []','''    pending = []
    held = {}
    def dispatch(r,more=False):
        slot=r['slot']
        r['sent']=clock()-start
        active[slot]=r
        pending.append(slot)
        send(slot,r['key'],n,more)
    def release(now):
        if not held:return
        # Only count progress of requests already streaming at reservation.
        for slot,r in list(held.items()):
            witness=r['witness']
            live=active.get(witness[0])
            if live is None or live['id']!=witness[1]:
                reason='finished'
            elif len(live['bursts'])-witness[2]>=pace:
                reason='progress'
            elif now-r['reserved']>=0.075:
                reason='budget'
            else:
                continue
            r['release']=reason
            dispatch(held.pop(slot))
            break''')
s=s.replace('assert slot not in active','assert slot not in active and slot not in held')
s=s.replace('        active[slot] = dict(id=cursor, item=item, key=k, slot=slot, sent=sent, tokens=[],bursts=[])','        r = dict(id=cursor, item=item, key=k, slot=slot, reserved=sent, tokens=[],bursts=[])')
s=s.replace('''        pending.append(slot)
        send(slot, k, n, more)''','''        if pace and n==256 and cursor>clients and len(prompts[k])>129:
            streaming=[x for x in active.values() if INTERACTIVE[x['item']] and x['bursts']]
            if streaming:
                oldest=min(streaming,key=lambda x:x['sent'])
                r['witness']=[oldest['slot'],oldest['id'],len(oldest['bursts'])]
                held[slot]=r
                return
        dispatch(r,more)''')
s=s.replace('        if not active:', '''        if not active and held:
            release(clock()-start)
        if not active:''')
s=s.replace('    return dict(clients=clients','        release(now)\n    return dict(pace=pace,clients=clients')
s=s.replace("assert last<=r['sent']", "assert last<=r['reserved']<=r['sent']").replace("last=r['sent']","last=r['reserved']")
s=s[:s.index('    assert arm in')]+'''    adaptive=True
    binary='long/adapt120/v2/bin/basalt'
'''+s[s.index('    cmd='):]
s=s.replace('STARFIRE_PACE_ROWS=arm,','')
s=s[:s.index("            for mode in")]+'''            for pace in ([3,1,0] if reverse else [0,1,3]):
                row=drive(q,c,'priority',256,send,receive,pace=pace)
                log.flush()
                with (out/'results.jsonl').open('a') as f:print(json.dumps(row),file=f)
                check(row)
                print(out.name,pace,round(len(q)*256/row['elapsed'],1),sum('witness' in r for r in row['requests']),flush=True)
'''+s[s.index("        print('QUIT'"):]
Path('controlled.py').write_text(s)
