#!/usr/bin/env python3
"""Positive completion gate for GPU sessions. A predecessor workflow is done only when its marker file exists and says so.
usage: gpu_gate.py MARKER [MARKER...]   exit 0 if every marker is complete, else 1 with the reason on stderr
Marker (JSON object): {"status": "complete", "finished_utc": "2026-12-08T16:06:27Z", ...}. Anything else (missing, empty, unparsable,
status other than "complete", no finished_utc) is NOT done. "No unit or waiter visible" never counts as done.
Exclusivity is separate: session_remote.sh holds `flock /run/foxfire-gpu.lock` on esnixi for the whole session."""
import json, pathlib, sys
def check(path):
    """-> (ok, reason)"""
    p = pathlib.Path(path)
    try:
        d = json.loads(p.read_text())
    except FileNotFoundError:
        return False, f"{p}: absent"
    except (OSError, ValueError) as e:
        return False, f"{p}: unreadable ({type(e).__name__})"
    if not isinstance(d, dict):
        return False, f"{p}: not a JSON object"
    if d.get("status") != "complete":
        return False, f"{p}: status {d.get('status')!r}, not 'complete'"
    if not d.get("finished_utc"):
        return False, f"{p}: no finished_utc"
    return True, f"{p}: complete at {d['finished_utc']}"
def main(argv):
    if not argv:
        print(__doc__, file=sys.stderr); return 2
    bad = 0
    for m in argv:
        ok, why = check(m)
        print(("ok   " if ok else "WAIT ") + why, file=sys.stderr)
        bad |= not ok
    return int(bool(bad))
if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
