#!/usr/bin/env python3
"""Run one FIRST LIGHT command and print one FOXFIRE_MEASURE line (the executor collects it).
    fl_step.py --step NAME [--smi-interval S] [--grace S] [--expect REGEX ...] [--mkdir DIR ...] -- COMMAND ...
Records: wall time, return code, SHA-256 and size of stdout and of stderr (the engine writes protocol data to stdout and logs to
stderr; the two are captured separately, byte for byte), the GPU memory time series (nvidia-smi, `<stdout-file>.gpu.jsonl`) with
the baseline before launch, the sample nearest the first stderr line that matches --load-marker (default: the engine's
"session is up" line, token_path.cpp:138; `basalt generate` prints its results on stdout only when the run ends, so stdout cannot
mark the end of loading) and the peak, per-process GPU memory when nvidia-smi reports it, counts and first-seen
times of stderr lines matching each --expect pattern (dispatch evidence, log wording only), and the time to exit when the command
is stopped by a signal. Sends SIGINT first on SIGTERM so the engine can shut down gracefully, and SIGKILL only after --grace
seconds. Starts nothing but COMMAND and `nvidia-smi` (`FL_NVIDIA_SMI` overrides the binary, for tests). Never imports a GPU library.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time

MEASURE = "FOXFIRE_MEASURE "


def smi_sample(binary: str):
    try:
        r = subprocess.run([binary, "--query-gpu=memory.used,memory.total,utilization.gpu", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=10)
        used, total, util = (float(x) for x in r.stdout.strip().splitlines()[0].split(","))
        return {"used_mib": used, "total_mib": total, "util_pct": util}
    except Exception:  # noqa: BLE001 - a missing or failing nvidia-smi must not kill the step
        return None


def smi_processes(binary: str):
    """[{pid, used_mib}] for compute processes, or None when nvidia-smi cannot say."""
    try:
        r = subprocess.run([binary, "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=10)
        if r.returncode != 0:
            return None
        rows = []
        for line in r.stdout.strip().splitlines():
            pid, used = (x.strip() for x in line.split(","))
            rows.append({"pid": int(pid), "used_mib": float(used)})
        return rows
    except Exception:  # noqa: BLE001
        return None


class Pump(threading.Thread):
    """Copies a pipe to a file unchanged and records when the first byte and each pattern's first match arrived."""

    def __init__(self, pipe, path, t0, patterns=()):
        super().__init__(daemon=True)
        self.pipe, self.path, self.t0 = pipe, path, t0
        self.first_byte_s = None
        self.patterns = [(p, re.compile(p)) for p in patterns]
        self.first_seen = {p: None for p, _ in self.patterns}
        self.counts = {p: 0 for p, _ in self.patterns}
        self.lines = {p: [] for p, _ in self.patterns}   # the first three matching lines of each pattern, verbatim (truncated)
        self.sha = hashlib.sha256()
        self.size = 0

    def run(self):
        with open(self.path, "wb") as f:
            for line in iter(self.pipe.readline, b""):
                now = time.time() - self.t0
                if self.first_byte_s is None:
                    self.first_byte_s = now
                f.write(line)
                f.flush()
                self.sha.update(line)
                self.size += len(line)
                if self.patterns:
                    text = line.decode(errors="replace")
                    for p, rx in self.patterns:
                        n = len(rx.findall(text))
                        if n:
                            self.counts[p] += n
                            if len(self.lines[p]) < 3:
                                self.lines[p].append(text.rstrip()[:300])
                            if self.first_seen[p] is None:
                                self.first_seen[p] = now


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--step", required=True)
    ap.add_argument("--smi-interval", type=float, default=1.0)
    ap.add_argument("--grace", type=float, default=30.0)
    ap.add_argument("--expect", action="append", default=[])
    ap.add_argument("--load-marker", default=r"session is up", help="stderr regex whose first match marks the end of model loading")
    ap.add_argument("--mkdir", action="append", default=[], help="create this directory first (the pinned HOME of a hermetic run)")
    ap.add_argument("--stdout-file")
    ap.add_argument("--stderr-file")
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    a = ap.parse_args(argv)
    cmd = a.cmd[1:] if a.cmd and a.cmd[0] == "--" else a.cmd
    if not cmd:
        print("no command", file=sys.stderr)
        return 2
    for d in a.mkdir:
        os.makedirs(d, exist_ok=True)
    smi = os.environ.get("FL_NVIDIA_SMI", "nvidia-smi")
    out_path = a.stdout_file or f"{a.step}.stdout"
    err_path = a.stderr_file or f"{a.step}.stderr"
    gpu_path = out_path + ".gpu.jsonl"
    # every file this wrapper writes has its directory created first, before the command starts: a pump that cannot open its
    # file would otherwise die and leave the engine writing into an undrained pipe (FL-01 attempt 2)
    for f in (out_path, err_path, gpu_path):
        os.makedirs(os.path.dirname(os.path.abspath(f)), exist_ok=True)
    before = smi_sample(smi)
    procs_before = smi_processes(smi)
    t0 = time.time()
    samples, stop = [], threading.Event()

    def poll():
        while not stop.wait(a.smi_interval):
            s = smi_sample(smi)
            if s:
                s["t_s"] = round(time.time() - t0, 3)
                samples.append(s)

    th = threading.Thread(target=poll, daemon=True)
    th.start()
    interrupted = {"at": None}
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    pump_out, pump_err = Pump(p.stdout, out_path, t0), Pump(p.stderr, err_path, t0, list(dict.fromkeys(a.expect + [a.load_marker])))
    pump_out.start()
    pump_err.start()

    def forward(signum, _frame):
        interrupted["at"] = time.time()
        p.send_signal(signal.SIGINT)

    signal.signal(signal.SIGTERM, forward)
    signal.signal(signal.SIGINT, forward)
    killed = False
    procs_peak = None
    last_proc_poll = 0.0
    while p.poll() is None:
        time.sleep(0.05)
        if time.time() - last_proc_poll > max(a.smi_interval, 1.0):
            last_proc_poll = time.time()
            ps = smi_processes(smi)
            if ps and (procs_peak is None or sum(x["used_mib"] for x in ps) > sum(x["used_mib"] for x in procs_peak)):
                procs_peak = ps
        if interrupted["at"] and time.time() - interrupted["at"] > a.grace:
            p.kill()
            killed = True
    rc = p.returncode
    pump_out.join(5)
    pump_err.join(5)
    stop.set()
    th.join(2)
    after = smi_sample(smi)
    wall = time.time() - t0
    with open(gpu_path, "w") as gf:
        for s in samples:
            gf.write(json.dumps(s, sort_keys=True) + "\n")
    first_out = pump_out.first_byte_s
    loaded_at = pump_err.first_seen.get(a.load_marker)
    after_load = None
    if loaded_at is not None and samples:
        after_load = min(samples, key=lambda s: abs(s["t_s"] - loaded_at))
    seen = [s["used_mib"] for s in samples] + ([before["used_mib"]] if before else [])
    rec = {"step": a.step, "returncode": rc, "wall_s": round(wall, 3),
           "stdout_sha256": pump_out.sha.hexdigest(), "stdout_bytes": pump_out.size,
           "stderr_sha256": pump_err.sha.hexdigest(), "stderr_bytes": pump_err.size,
           "gpu_before": before, "gpu_after": after, "gpu_peak_used_mib": max(seen) if seen else None,
           "gpu_after_load": after_load, "load_marker": a.load_marker, "load_marker_s": loaded_at, "first_stdout_line_s": first_out,
           "gpu_samples": len(samples), "gpu_samples_file": gpu_path, "smi_interval_s": a.smi_interval,
           "gpu_processes_before": procs_before, "gpu_processes_at_peak": procs_peak,
           "expect_counts": {k: v for k, v in pump_err.counts.items() if k in a.expect}, "expect_first_seen_s": dict(pump_err.first_seen),
           "expect_lines": pump_err.lines,
           "signalled": interrupted["at"] is not None, "killed_after_grace": killed,
           "exit_latency_s": round(time.time() - interrupted["at"], 3) if interrupted["at"] else None}
    print(MEASURE + json.dumps(rec, sort_keys=True))
    return 0 if rc == 0 else (rc if rc and rc > 0 else 1)


if __name__ == "__main__":
    sys.exit(main())
