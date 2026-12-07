"""SUBSTITUTE for Nsight Systems (hardware-dependent). `nsys profile [options] -o OUT -- TARGET ARGS`: honours --delay, --duration and --kill (default sigterm, as the real tool signals the
application when the capture ends; `none` leaves it running), ignores SIGINT while the application runs (a SIGINT to the launcher leaves the application running with --kill=none),
records the capture start and stop, and writes OUT.nsys-rep and OUT.sqlite only after the application exited (a launcher that is killed leaves no trace). The application runs in a process
group of its own, as measured on the pinned 2026.1.3.425 (tests/wildfire/fixtures/profiler/fake_nsys.py), and `--kill` signals that group."""
import json
import os
import signal
import sqlite3
import subprocess
import sys
import threading
import time


def main(argv):
    if argv[:1] == ["--version"]:
        print("NVIDIA Nsight Systems STUB (no GPU)")
        return 0
    if argv[:1] != ["profile"] or "--" not in argv:
        print("nsys stub: only `profile ... -- target` is implemented", file=sys.stderr)
        return 2
    i = argv.index("--")
    opts, target = argv[1:i], argv[i + 1:]
    kv = {}
    for k, a in enumerate(opts):
        if a.startswith("--") and "=" in a:
            kv[a.split("=", 1)[0]] = a.split("=", 1)[1]
    out = opts[opts.index("-o") + 1] if "-o" in opts else "report"
    delay, duration, kill = float(kv.get("--delay", 0)), float(kv.get("--duration", 0)), kv.get("--kill", "sigterm")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    t0 = time.monotonic()
    proc = subprocess.Popen(target, start_new_session=True)
    events = []
    signal.signal(signal.SIGINT, signal.SIG_IGN)

    def capture():
        time.sleep(delay)
        events.append({"ev": "capture_start", "t": round(time.monotonic() - t0, 3)})
        time.sleep(duration)
        events.append({"ev": "capture_stop", "t": round(time.monotonic() - t0, 3)})
        if kill != "none" and proc.poll() is None:
            events.append({"ev": "target_signalled", "signal": "SIGTERM", "t": round(time.monotonic() - t0, 3)})
            os.killpg(proc.pid, signal.SIGTERM)
    if duration or delay:
        threading.Thread(target=capture, daemon=True).start()
    rc = proc.wait()
    events.append({"ev": "target_exit", "rc": rc, "t": round(time.monotonic() - t0, 3)})
    open(out + ".nsys-rep", "wb").write(b"STUB-NSYS-REP\n" + json.dumps(events).encode())
    db = sqlite3.connect(out + ".sqlite")
    db.execute("create table STUB_CAPTURE (ev text, t real)")
    db.executemany("insert into STUB_CAPTURE values (?, ?)", [(e["ev"], e.get("t", 0)) for e in events])
    # a node-level trace lists the kernels inside the captured graphs. SUBSTITUTE CONTENT: three synthetic kernel names (marked STUB), so that dispatch_families.py enumerate runs on a
    # trace-shaped table. Real kernel names, launch counts and the native-FP4 / integer-dot / tensor-core families are a GPU-only contract.
    if kv.get("--cuda-graph-trace") == "node":
        db.execute("create table StringIds (id integer primary key, value text)")
        db.execute("create table CUPTI_ACTIVITY_KIND_KERNEL (start integer, end integer, deviceId integer, streamId integer, demangledName integer, correlationId integer, graphId integer)")
        names = ["STUB_kernel_alpha", "STUB_kernel_beta", "STUB_kernel_gamma"]
        db.executemany("insert into StringIds values (?, ?)", list(enumerate(names, 1)))
        db.executemany("insert into CUPTI_ACTIVITY_KIND_KERNEL values (?, ?, 0, 7, ?, ?, 1)", [(1000 * i, 1000 * i + 500, i % 3 + 1, i) for i in range(12)])
    db.commit()
    db.close()
    return 0 if rc == 0 else rc
