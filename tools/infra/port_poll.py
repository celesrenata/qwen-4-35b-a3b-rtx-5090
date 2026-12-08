#!/usr/bin/env python3
"""Poll listening TCP sockets (lsof) every 0.2 s and log (node id, port) pairs for ports below 32768. usage: port_poll.py CURRENT_FILE OUT.json
Run next to a SERIAL pytest with -p port_trace_plugin; kill with SIGTERM to flush."""
import json, signal, subprocess, sys, time
cur, out = sys.argv[1], sys.argv[2]
seen = {}
def listening():
    r = subprocess.run(["lsof", "-nP", "-iTCP", "-sTCP:LISTEN", "-Fn"], capture_output=True, text=True, timeout=5).stdout
    return {int(l.rsplit(":", 1)[1]) for l in r.splitlines() if l.startswith("n") and ":" in l}
base = listening()  # ports already in use before the run are ignored
def flush(*_):
    json.dump({k: sorted(v) for k, v in seen.items()}, open(out, "w"), indent=1); sys.exit(0)
signal.signal(signal.SIGTERM, flush)
while True:
    try:
        ports = listening() - base
        t = open(cur).read().strip()
        for p in ports:
            if p < 32768 and t:
                seen.setdefault(t.split("::")[0], set()).add(p)
    except Exception:
        pass
    time.sleep(0.2)
