"""SUBSTITUTE for nvidia-smi (hardware-dependent): answers the queries the harness and the controller make from a synthetic GPU state file written by the stub engine
({total_mib, base_mib, procs: {pid: mib}}). A process that is no longer alive holds nothing, as on a real card."""
import json
import os
import sys


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def main(argv, state_path, call_log=None):
    try:
        d = json.load(open(state_path))
    except (OSError, ValueError):
        d = {"total_mib": 32607, "base_mib": 600, "procs": {}}
    procs = {int(k): v for k, v in d.get("procs", {}).items() if alive(int(k))}
    used = d.get("base_mib", 600) + sum(procs.values())
    q = next((a for a in argv if a.startswith("--query-gpu=")), None)
    c = next((a for a in argv if a.startswith("--query-compute-apps=")), None)
    if q:
        vals = {"memory.used": used, "memory.total": d.get("total_mib", 32607), "utilization.gpu": 90 if procs else 0, "power.draw": 300.0 if procs else 30.0,
                "clocks.sm": 2400, "clocks.mem": 14000, "temperature.gpu": 55}
        print(", ".join(str(vals.get(f.strip(), 0)) for f in q.split("=", 1)[1].split(",")))
        return 0
    if c:
        fields = c.split("=", 1)[1].split(",")
        for pid, mib in sorted(procs.items()):
            print(", ".join(str(pid) if f == "pid" else str(mib) for f in fields))
        return 0
    print("nvidia-smi stub: SYNTHETIC GPU state", file=sys.stderr)
    return 0
