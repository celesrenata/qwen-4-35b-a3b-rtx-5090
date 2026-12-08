#!/usr/bin/env python3
"""Run a command, sample whole-process-tree CPU% and RSS (psutil), write a JSON summary.

usage: measure.py OUT.json -- CMD ...
CPU% is summed over the tree (100 = one core); host_cpu% is system-wide (0-100). Peak RSS is the max summed RSS seen
at a 0.5 s sample. The command runs in the foreground with inherited stdio (needed by tests/quantize/test_firstlight.py).
"""
import json, os, subprocess, sys, threading, time
import psutil

def main():
    out, cmd = sys.argv[1], sys.argv[sys.argv.index("--") + 1:]
    t0 = time.time()
    p = subprocess.Popen(cmd)
    root = psutil.Process(p.pid)
    samples, stop, procs = [], threading.Event(), {root.pid: root}
    psutil.cpu_percent(None)

    def sample():
        while not stop.wait(0.5):
            cpu = rss = 0
            try:
                for c in root.children(recursive=True):
                    procs.setdefault(c.pid, c)  # keep the Process objects: cpu_percent needs the previous call on the same object
                for q in [procs[k] for k in list(procs)]:
                    try:
                        cpu += q.cpu_percent(None); rss += q.memory_info().rss
                    except psutil.Error:
                        pass
            except psutil.Error:
                pass
            samples.append((cpu, rss, psutil.cpu_percent(None), psutil.virtual_memory().used))
    th = threading.Thread(target=sample, daemon=True); th.start()
    try:
        rc = p.wait()
    except KeyboardInterrupt:
        p.wait(); rc = p.returncode
    stop.set(); th.join()
    el = time.time() - t0
    n = max(len(samples), 1)
    res = dict(cmd=cmd, rc=rc, elapsed_s=round(el, 2), host=os.uname().nodename, ncpu=psutil.cpu_count(),
               tree_cpu_avg_pct=round(sum(s[0] for s in samples) / n, 1), tree_cpu_peak_pct=round(max((s[0] for s in samples), default=0), 1),
               host_cpu_avg_pct=round(sum(s[2] for s in samples) / n, 1), host_cpu_peak_pct=round(max((s[2] for s in samples), default=0), 1),
               peak_tree_rss_mb=round(max((s[1] for s in samples), default=0) / 2**20), peak_host_used_mb=round(max((s[3] for s in samples), default=0) / 2**20))
    json.dump(res, open(out, "w"), indent=1); print(json.dumps(res))
    sys.exit(rc)

main()
