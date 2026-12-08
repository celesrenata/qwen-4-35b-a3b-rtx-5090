"""Detection only (run serially): after every test, stat all tracked files and record the tests that changed one (mtime or size).
Such tests write into the shared checkout and must not overlap with tests that read those files.
Output: $FF_MUTATIONS (json {nodeid: [paths]}), written at session end."""
import json, os, subprocess
_snap, _hits = {}, {}
def _stat(root):
    out = {}
    for p in subprocess.check_output(["git", "ls-files", "-z"], cwd=root).decode().split("\0"):
        if p:
            try:
                s = os.stat(os.path.join(root, p)); out[p] = (s.st_mtime_ns, s.st_size)
            except OSError:
                out[p] = None
    return out
def pytest_sessionstart(session):
    global _snap; _snap = _stat(str(session.config.rootpath))
def pytest_runtest_logfinish(nodeid, location):
    global _snap
    import pytest
    new = _stat(os.getcwd())
    ch = sorted(k for k in new if new[k] != _snap.get(k))
    if ch:
        _hits[nodeid] = ch
    _snap = new
def pytest_sessionfinish(session, exitstatus):
    json.dump(_hits, open(os.environ["FF_MUTATIONS"], "w"), indent=1)
