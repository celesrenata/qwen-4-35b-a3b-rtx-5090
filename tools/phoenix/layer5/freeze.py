#!/usr/bin/env python3
"""Freeze and verify the final split.

  freeze.py freeze [--refreeze]   write final.manifest.json (sha256 of every final-split file)
  freeze.py verify                exit 1 if any final-split file was added, removed or changed

Frozen material: tasks/final/**, src/final/**, taskdefs/final.py. The harness code (run.py, harness.py,
grade.py, ...) is not frozen, because harness defects must stay fixable; its hashes are recorded in every
run summary instead.
"""
import hashlib
import json
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
MANIFEST = "final.manifest.json"


def sha256(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def final_files(root=HERE):
    root = pathlib.Path(root)
    files = []
    for base in (root / "tasks" / "final", root / "src" / "final"):
        files += [p for p in base.rglob("*") if p.is_file()]
    files.append(root / "taskdefs" / "final.py")
    keep = [p for p in files if "__pycache__" not in p.parts and p.suffix != ".pyc"]
    return sorted(str(p.relative_to(root)) for p in keep)


def current_hashes(root=HERE):
    return {rel: sha256(pathlib.Path(root) / rel) for rel in final_files(root)}


def verify(root=HERE):
    """Return a list of problems (empty when the final split matches its manifest)."""
    manifest_path = pathlib.Path(root) / MANIFEST
    if not manifest_path.exists():
        return ["%s does not exist: the final split is not frozen" % MANIFEST]
    frozen = json.loads(manifest_path.read_text())["files"]
    now = current_hashes(root)
    problems = ["changed: " + f for f in sorted(frozen) if f in now and now[f] != frozen[f]]
    problems += ["missing: " + f for f in sorted(set(frozen) - set(now))]
    problems += ["added: " + f for f in sorted(set(now) - set(frozen))]
    return problems


def main(argv):
    if len(argv) >= 2 and argv[1] == "freeze":
        path = HERE / MANIFEST
        if path.exists() and "--refreeze" not in argv:
            print("%s already exists; pass --refreeze to replace it (only before candidate testing)" % MANIFEST)
            return 2
        files = current_hashes()
        path.write_text(json.dumps({
            "split": "final", "frozen_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "n_files": len(files), "files": files}, indent=1) + "\n")
        print("froze %d files into %s" % (len(files), MANIFEST))
        return 0
    if len(argv) == 2 and argv[1] == "verify":
        problems = verify()
        for p in problems:
            print("FROZEN SPLIT VIOLATION:", p)
        if problems:
            return 1
        print("final split verified: %d files match %s" % (len(current_hashes()), MANIFEST))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
