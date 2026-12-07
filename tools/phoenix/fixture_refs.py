#!/usr/bin/env python3
"""PHOENIX: immutable references to gitignored fixture data that a git worktree does not contain (CPU only).
    python3 tools/phoenix/fixture_refs.py manifest [--source DIR] [--out fixture_refs.json]   hash every missing fixture
    python3 tools/phoenix/fixture_refs.py verify   --manifest fixture_refs.json [--source DIR] exit 5 if any hash differs
    python3 tools/phoenix/fixture_refs.py materialize --manifest fixture_refs.json [--source DIR] [--dest /tmp/ph-fixtures]
Fixtures are the entries that exist under SOURCE (the main checkout) but not in the repo being tested:
recon/raw/*, results/*/raw, work/packs/*.basalt, work/models/*, work/upstream/* and third_party/*. A file is pinned by its SHA-256, a directory by the SHA-256 of its
sorted "relpath NUL file-sha256" lines. `materialize` verifies the hashes first, then writes only under --dest
(default /tmp/ph-fixtures): `links/<relpath>` symlinks to the read-only source (links dirs are chmod a-w) and
`overlay/`, a throwaway local clone of the repo (history included, objects hardlinked and never written) with the
working copies of tracked files copied over and the same symlinks added, so tests that hard-code
repo-relative paths run unmodified. Nothing is written into the repo, the source, or any other worktree.
Exit codes: 0 ok, 5 hash mismatch or missing source, 2 usage / refused path.
"""
import argparse
import hashlib
import json
import os
import pathlib
import shutil
import stat
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_DEST = pathlib.Path("/tmp/ph-fixtures")
PATTERNS = ("recon/raw/*", "results/*/raw", "work/packs/*.basalt", "work/models/*", "work/upstream/*", "third_party/*")
FORBIDDEN_PARTS = ("flightcheck-wt",)


def default_source(repo=REPO):
    """The main checkout that owns this worktree (parent of the shared .git directory)."""
    out = subprocess.run(["git", "-C", str(repo), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                         capture_output=True, text=True, check=True).stdout.strip()
    return pathlib.Path(out).parent


def _refuse(path):
    if any(p in pathlib.Path(path).resolve().parts for p in FORBIDDEN_PARTS):
        raise SystemExit(f"fixture_refs: refusing path inside a protected worktree: {path}")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()


def sha256_tree(path):
    path = pathlib.Path(path)
    lines = []
    for p in sorted(q for q in path.rglob("*") if q.is_file()):
        lines.append(f"{p.relative_to(path).as_posix()}\0{sha256_file(p)}\n")
    return hashlib.sha256("".join(lines).encode()).hexdigest(), len(lines)


def digest(path):
    path = pathlib.Path(path)
    if path.is_dir():
        d, n = sha256_tree(path)
        return {"kind": "dir", "sha256": d, "files": n}
    return {"kind": "file", "sha256": sha256_file(path), "bytes": path.stat().st_size}


def discover(source, repo=REPO):
    """Relative paths present under source and absent from repo (the gitignored data a worktree lacks)."""
    source, repo = pathlib.Path(source), pathlib.Path(repo)
    found = set()
    for pat in PATTERNS:
        for p in source.glob(pat):
            rel = p.relative_to(source)
            if not (repo / rel).exists():
                found.add(rel.as_posix())
    return sorted(found)


def build_manifest(source, repo=REPO):
    _refuse(source)
    return {"source": str(pathlib.Path(source).resolve()),
            "entries": {rel: digest(pathlib.Path(source) / rel) for rel in discover(source, repo)}}


def verify(manifest, source=None):
    """Return a list of problems (empty when every pinned entry still has its recorded hash)."""
    src = pathlib.Path(source or manifest["source"])
    _refuse(src)
    bad = []
    for rel, want in manifest["entries"].items():
        p = src / rel
        if not p.exists():
            bad.append(f"{rel}: missing under {src}")
        elif digest(p)["sha256"] != want["sha256"]:
            bad.append(f"{rel}: sha256 differs from the pinned value")
    return bad


def _lock(path):
    path.chmod(path.stat().st_mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))


def materialize(manifest, dest=DEFAULT_DEST, source=None, repo=REPO):
    dest, repo = pathlib.Path(dest), pathlib.Path(repo)
    src = pathlib.Path(source or manifest["source"])
    _refuse(dest)
    _refuse(src)
    if dest.resolve() in (repo.resolve(), src.resolve()) or repo.resolve() in dest.resolve().parents:
        raise SystemExit(f"fixture_refs: dest must be outside the repo and the source: {dest}")
    problems = verify(manifest, src)
    if problems:
        raise SystemExit("fixture_refs: not materializing, " + "; ".join(problems))
    if dest.exists():
        for p in dest.rglob("*"):
            if p.is_dir() and not p.is_symlink():
                p.chmod(0o755)
        dest.chmod(0o755)
        shutil.rmtree(dest)
    links, overlay = dest / "links", dest / "overlay"
    overlay.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "clone", "-q", "--local", str(repo), str(overlay)], check=True)
    tracked = subprocess.run(["git", "-C", str(repo), "ls-files", "-z"], capture_output=True, check=True).stdout
    for name in filter(None, tracked.decode().split("\0")):
        s = repo / name
        if s.is_file():
            (overlay / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(s, overlay / name, follow_symlinks=False)
    for rel in manifest["entries"]:
        for base in (links, overlay):
            link = base / rel
            link.parent.mkdir(parents=True, exist_ok=True)
            if not link.exists() and not link.is_symlink():
                link.symlink_to(src / rel)
    for d in sorted((q for q in links.rglob("*") if q.is_dir() and not q.is_symlink()), reverse=True):
        _lock(d)
    _lock(links)
    return {"PHOENIX_FIXTURE_LINKS": str(links), "PHOENIX_FIXTURE_OVERLAY": str(overlay)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("manifest", "verify", "materialize"))
    ap.add_argument("--source")
    ap.add_argument("--manifest")
    ap.add_argument("--out")
    ap.add_argument("--dest", default=str(DEFAULT_DEST))
    a = ap.parse_args(argv)
    try:
        if a.cmd == "manifest":
            m = build_manifest(a.source or default_source())
            text = json.dumps(m, indent=1, sort_keys=True) + "\n"
            if a.out:
                pathlib.Path(a.out).write_text(text)
            else:
                sys.stdout.write(text)
            return 0
        if not a.manifest:
            ap.error("--manifest is required")
        m = json.loads(pathlib.Path(a.manifest).read_text())
        if a.cmd == "verify":
            bad = verify(m, a.source)
            for b in bad:
                print(b, file=sys.stderr)
            return 5 if bad else 0
        for k, v in materialize(m, a.dest, a.source).items():
            print(f"export {k}={v}")
        return 0
    except SystemExit as e:
        if isinstance(e.code, str):
            print(e.code, file=sys.stderr)
            return 5 if "not materializing" in e.code else 2
        raise


if __name__ == "__main__":
    sys.exit(main())
