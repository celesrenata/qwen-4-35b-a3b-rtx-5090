#!/usr/bin/env python3
"""Run one FIRST LIGHT command and print FOXFIRE_MEASURE lines (the executor collects them).

    fl_step.py --step NAME [--smi-interval S] [--grace S] [--expect REGEX ...] -- COMMAND ...

Records: wall time, return code, SHA-256 and size of stdout (the engine writes protocol data to stdout and logs to stderr),
peak and baseline GPU memory from nvidia-smi samples, counts of stderr lines matching each --expect pattern (dispatch
evidence), and, when the command is stopped by a signal, the time it took to exit. Sends SIGINT first on SIGTERM so the
engine can shut down gracefully, and SIGKILL only after --grace seconds. It starts nothing but COMMAND and `nvidia-smi`
(`FL_NVIDIA_SMI` overrides the binary, for tests). Never imports a GPU library.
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


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--step", required=True)
    ap.add_argument("--smi-interval", type=float, default=1.0)
    ap.add_argument("--grace", type=float, default=30.0)
    ap.add_argument("--expect", action="append", default=[])
    ap.add_argument("--stdout-file")
    ap.add_argument("--stderr-file")
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    a = ap.parse_args(argv)
    cmd = a.cmd[1:] if a.cmd and a.cmd[0] == "--" else a.cmd
    if not cmd:
        print("no command", file=sys.stderr)
        return 2
    smi = os.environ.get("FL_NVIDIA_SMI", "nvidia-smi")
    before = smi_sample(smi)
    samples, stop = [], threading.Event()

    def poll():
        while not stop.wait(a.smi_interval):
            s = smi_sample(smi)
            if s:
                samples.append(s)
    th = threading.Thread(target=poll, daemon=True)
    th.start()
    out_path = a.stdout_file or f"{a.step}.stdout"
    err_path = a.stderr_file or f"{a.step}.stderr"
    t0 = time.time()
    interrupted = {"at": None}
    with open(out_path, "wb") as fo, open(err_path, "wb") as fe:
        p = subprocess.Popen(cmd, stdout=fo, stderr=fe)

        def forward(signum, _frame):
            interrupted["at"] = time.time()
            p.send_signal(signal.SIGINT)
        signal.signal(signal.SIGTERM, forward)
        signal.signal(signal.SIGINT, forward)
        killed = False
        while p.poll() is None:
            time.sleep(0.05)
            if interrupted["at"] and time.time() - interrupted["at"] > a.grace:
                p.kill()
                killed = True
        rc = p.returncode
    stop.set()
    th.join(2)
    after = smi_sample(smi)
    wall = time.time() - t0
    err_text = open(err_path, errors="replace").read()
    h = hashlib.sha256(open(out_path, "rb").read()).hexdigest()
    rec = {"step": a.step, "returncode": rc, "wall_s": round(wall, 3), "stdout_sha256": h, "stdout_bytes": os.path.getsize(out_path),
           "stderr_bytes": len(err_text.encode()), "gpu_before": before, "gpu_after": after,
           "gpu_peak_used_mib": max([s["used_mib"] for s in samples] + ([before["used_mib"]] if before else []) or [None]) if (samples or before) else None,
           "gpu_samples": len(samples), "expect_counts": {pat: len(re.findall(pat, err_text, re.M)) for pat in a.expect},
           "signalled": interrupted["at"] is not None, "killed_after_grace": killed,
           "exit_latency_s": round(time.time() - interrupted["at"], 3) if interrupted["at"] else None}
    print(MEASURE + json.dumps(rec, sort_keys=True))
    return 0 if rc == 0 else (rc if rc and rc > 0 else 1)


if __name__ == "__main__":
    sys.exit(main())
