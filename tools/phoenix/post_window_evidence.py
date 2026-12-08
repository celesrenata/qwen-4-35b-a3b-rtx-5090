#!/usr/bin/env python3
"""Evidence processing that does not need the GPU or the outage: sha256 manifest of a finished run root and optional offline analysis commands, run AFTER Inkling is restored.
    post_window_evidence.py RUN_ROOT [--out MANIFEST] [--workers 4] [--lock /run/qwen4-window] [--require-active UNIT] [--no-wait-check] [-- ANALYSIS_CMD ARGS...]
Nothing here replaces an in-window check: guards, memory protection, release checks, gate steps that later cells depend on and the restoration verification stay in the window.
This tool only moves work that is evidence bookkeeping (hashing every raw file, parsing traces for a record) to the time after the window.
Refuses (exit 3) while the window lock exists or UNIT (default `inkling`) is not active, so it can never delay the outage or compete with the engine for CPU and disk.
Reuse of verified identities: a file whose (size, mtime_ns) equals its row in an existing manifest keeps that sha256 (run roots are immutable after the window; any change in size or mtime rehashes).
Runs at nice 19. Exit 0 manifest written (and analysis exit 0), 3 refused, else the analysis exit code."""
from __future__ import annotations
import argparse, concurrent.futures as cf, hashlib, json, os, pathlib, subprocess, sys
def sha256_file(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()
def load_prior(path: pathlib.Path) -> dict[str, dict]:
    if not path.is_file():
        return {}
    try:
        return {r["path"]: r for r in json.loads(path.read_text())["files"]}
    except (ValueError, KeyError, TypeError):
        return {}
def build_manifest(root: pathlib.Path, prior: dict[str, dict] | None = None, workers: int = 4) -> dict:
    prior = prior or {}
    files = sorted(p for p in root.rglob("*") if p.is_file() and not p.is_symlink())
    def one(p: pathlib.Path) -> dict:
        rel, st = str(p.relative_to(root)), p.stat()
        old = prior.get(rel)
        if old and old.get("size") == st.st_size and old.get("mtime_ns") == st.st_mtime_ns and old.get("sha256"):
            return {"path": rel, "size": st.st_size, "mtime_ns": st.st_mtime_ns, "sha256": old["sha256"], "reused": True}
        return {"path": rel, "size": st.st_size, "mtime_ns": st.st_mtime_ns, "sha256": sha256_file(p), "reused": False}
    with cf.ThreadPoolExecutor(max(1, workers)) as ex:
        rows = list(ex.map(one, files))
    return {"schema": "foxfire-evidence-sha256-v1", "root": str(root), "files": rows, "hashed": sum(not r["reused"] for r in rows), "reused": sum(r["reused"] for r in rows)}
def window_state(lock: str, unit: str | None) -> str:
    """-> '' when the window is over and the unit (if named) is active, else the reason to refuse."""
    if lock and os.path.exists(lock):
        return f"window lock {lock} exists"
    if unit:
        r = subprocess.run(["systemctl", "is-active", unit], capture_output=True, text=True)
        if r.stdout.strip() != "active":
            return f"{unit} is {r.stdout.strip() or 'unknown'}, not active"
    return ""
def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = []
    if "--" in argv:
        i = argv.index("--"); argv, cmd = argv[:i], argv[i + 1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("run_root"); ap.add_argument("--out"); ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--lock", default="/run/qwen4-window"); ap.add_argument("--require-active", default="inkling")
    ap.add_argument("--no-wait-check", action="store_true", help="tests only: skip the window checks")
    a = ap.parse_args(argv)
    why = "" if a.no_wait_check else window_state(a.lock, a.require_active)
    if why:
        print(f"REFUSED: {why}; evidence processing waits for the restored host", file=sys.stderr)
        return 3
    try:
        os.nice(19)
    except OSError:
        pass
    root = pathlib.Path(a.run_root)
    out = pathlib.Path(a.out) if a.out else root.parent / (root.name + ".evidence-sha256.json")
    m = build_manifest(root, load_prior(out), a.workers)
    out.write_text(json.dumps(m, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"manifest": str(out), "files": len(m["files"]), "hashed": m["hashed"], "reused": m["reused"]}))
    return subprocess.run(cmd).returncode if cmd else 0
if __name__ == "__main__":
    sys.exit(main())
