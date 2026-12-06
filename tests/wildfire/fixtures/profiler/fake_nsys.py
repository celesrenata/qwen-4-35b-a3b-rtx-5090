#!/usr/bin/env python3
"""CPU model of `nsys profile` lifecycle semantics for the profiler fixture. It reproduces what was measured on the pinned Nsight Systems 2026.1.3.425 with a CPU-only dummy
process (docs/GRIDLOCK_PROFILING_METHOD.md Correction 2), not the profiler itself:
  - the application runs as a child in its own process group; --delay S then --duration S define the capture
  - at the end of the capture, `--kill` (default sigterm) is sent to the application's process group; `--kill=none` sends nothing
  - SIGINT delivered to this wrapper is not forwarded when --kill=none (the application keeps running)
  - when the application exits, the report (.nsys-rep, and .sqlite with --export=sqlite) is written and the wrapper exits with the application's return code
  fake_nsys.py profile [--delay=S] [--duration=S] [--kill=none|sigterm|sigkill] [--export=sqlite] [-o PREFIX] [other --options ignored] -- APP ARGS"""
import os
import signal
import subprocess
import sys
import threading
import time
def main():
    a = sys.argv[2:]
    app = a[a.index("--") + 1:]
    opts = a[:a.index("--")]
    o = {k.split("=", 1)[0]: k.split("=", 1)[1] for k in opts if k.startswith("--") and "=" in k}
    out = opts[opts.index("-o") + 1] if "-o" in opts else "nsys-report"
    child = subprocess.Popen(app, start_new_session=True)
    signal.signal(signal.SIGINT, signal.SIG_IGN if o.get("--kill") == "none" else (lambda *_: os.killpg(child.pid, signal.SIGTERM)))
    delay, dur = float(o.get("--delay", 0)), float(o.get("--duration", 0))
    def capture():
        time.sleep(delay + dur)
        kill = o.get("--kill", "sigterm")
        if dur > 0 and kill != "none" and child.poll() is None:
            os.killpg(child.pid, signal.SIGKILL if kill == "sigkill" else signal.SIGTERM)
    threading.Thread(target=capture, daemon=True).start()
    rc = child.wait()
    for ext in (".nsys-rep",) + ((".sqlite",) if "sqlite" in o.get("--export", "") else ()):
        with open(out + ext, "w") as f:
            f.write("trace\n")
    sys.exit(rc if rc >= 0 else 128 - rc)
main()
