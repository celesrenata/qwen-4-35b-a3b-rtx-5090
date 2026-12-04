"""Dependency profile lock files (pins/*.lock) and their file manifests (pins/manifests/*.manifest).

A lock file is INI with strict duplicate detection. Every component is named by an immutable identifier: a 40-hex
git commit, or a Hugging Face commit whose per-file content hashes are recorded in a manifest. Branch names, tags
and `latest` are rejected. A manifest line is `<algo>:<hex> <bytes> <path>` where algo is `sha256` (the Hugging Face
LFS object id, i.e. the SHA-256 of the file content) or `gitblob` (git's SHA-1 of `blob <n>\\0<content>`).

CLI:  lockfiles.py manifest TREE.json OUT.manifest      build a manifest from a saved Hugging Face tree listing
      lockfiles.py verify [--hash] [LOCK ...]            static checks, plus local checks where local_path exists
"""
from __future__ import annotations
import configparser
import hashlib
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
PINS = ROOT / "pins"
PROFILES = ("reference", "radixark-repro", "foxfire-candidate")
HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
KINDS = {
    "hf-model": ("repo", "rev", "manifest", "manifest_sha256"),
    "git": ("repo", "rev"),
    "patch": ("file", "sha256", "applies_to"),
    "python": ("interpreter", "packages"),
    "file": ("file", "sha256"),
    "artifact": ("file", "sha256", "bytes", "produced_by"),
    "observation": ("repo", "rev", "reason"),
}
STATUSES = {"pinned", "candidate-not-adopted", "observation-only", "derived"}


class LockError(ValueError):
    pass


def parse_lock(path) -> tuple[dict, dict]:
    cp = configparser.ConfigParser(strict=True, interpolation=None, delimiters=("=",), comment_prefixes=("#",))
    cp.optionxform = str
    try:
        cp.read_string(pathlib.Path(path).read_text())
    except configparser.Error as e:
        raise LockError(f"{path}: {e}") from e
    if "profile" not in cp:
        raise LockError(f"{path}: no [profile] section")
    return dict(cp["profile"]), {s[len("component."):]: dict(cp[s]) for s in cp.sections() if s.startswith("component.")}


def sha256_file(p, chunk=16 << 20) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(chunk), b""):
            h.update(b)
    return h.hexdigest()


def gitblob_sha1(p) -> str:
    p = pathlib.Path(p)
    h = hashlib.sha1(f"blob {p.stat().st_size}\0".encode())
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(16 << 20), b""):
            h.update(b)
    return h.hexdigest()


def manifest_from_tree(tree: list[dict]) -> str:
    lines = []
    for x in sorted((x for x in tree if x.get("type") == "file"), key=lambda x: x["path"]):
        lfs = x.get("lfs")
        ident = f"sha256:{lfs['oid']}" if lfs else f"gitblob:{x['oid']}"
        lines.append(f"{ident} {x['size']} {x['path']}")
    return "\n".join(lines) + "\n"


def read_manifest(path) -> dict[str, tuple[str, int]]:
    out: dict[str, tuple[str, int]] = {}
    for n, line in enumerate(pathlib.Path(path).read_text().splitlines(), 1):
        ident, size, rel = line.split(" ", 2)
        if rel in out:
            raise LockError(f"{path}:{n}: duplicate path {rel}")
        out[rel] = (ident, int(size))
    return out


def check_lock(path, *, local=True, hash_content=False) -> list[str]:
    """Return the defects of one lock file ([] when it is well formed and every locally checkable item matches)."""
    bad: list[str] = []
    try:
        prof, comps = parse_lock(path)
    except LockError as e:
        return [str(e)]
    if prof.get("name") != pathlib.Path(path).stem:
        bad.append(f"profile name {prof.get('name')!r} != file stem")
    for name, c in comps.items():
        kind = c.get("kind")
        if kind not in KINDS:
            bad.append(f"{name}: unknown kind {kind!r}")
            continue
        if c.get("status") not in STATUSES:
            bad.append(f"{name}: status {c.get('status')!r} not in {sorted(STATUSES)}")
        for k in KINDS[kind]:
            if k not in c:
                bad.append(f"{name}: missing {k}")
        if "rev" in c and not HEX40.match(c["rev"]):
            bad.append(f"{name}: rev {c['rev']!r} is not an immutable 40-hex commit")
        if "sha256" in c and not HEX64.match(c["sha256"]):
            bad.append(f"{name}: sha256 malformed")
        if kind == "hf-model" and "manifest" in c:
            mp = ROOT / c["manifest"]
            if not mp.exists():
                bad.append(f"{name}: manifest {c['manifest']} missing")
                continue
            if sha256_file(mp) != c["manifest_sha256"]:
                bad.append(f"{name}: manifest SHA-256 differs from the lock")
            if not local or "local_path" not in c or not (ROOT / c["local_path"]).exists():
                continue
            man, lp = read_manifest(mp), ROOT / c["local_path"]
            for rel, (ident, size) in man.items():
                f = lp / rel
                if not f.exists():
                    if c.get("local_subset") != "weights-and-config":
                        bad.append(f"{name}: local file {rel} missing")
                    continue
                if f.stat().st_size != size:
                    bad.append(f"{name}: {rel} size {f.stat().st_size} != {size}")
                elif hash_content or ident.startswith("sha256:") and size < (64 << 20):
                    algo, hx = ident.split(":")
                    got = sha256_file(f) if algo == "sha256" else gitblob_sha1(f)
                    if got != hx:
                        bad.append(f"{name}: {rel} {algo} mismatch")
        if kind == "git" and local and "local_path" in c and (ROOT / c["local_path"]).exists():
            r = subprocess.run(["git", "-C", str(ROOT / c["local_path"]), "rev-parse", "HEAD"], capture_output=True, text=True)
            if r.returncode or r.stdout.strip() != c["rev"]:
                bad.append(f"{name}: local HEAD {r.stdout.strip()!r} != locked {c['rev']}")
        if kind in ("patch", "file", "artifact") and local and "file" in c and (ROOT / c["file"]).exists():
            if sha256_file(ROOT / c["file"]) != c["sha256"] and not (kind == "artifact" and not hash_content):
                bad.append(f"{name}: {c['file']} SHA-256 differs from the lock")
    return bad


def check_independence(locks: dict[str, tuple[dict, dict]]) -> list[str]:
    """Profiles stand alone: no component of one refers to another by name, and no `rev` is a symbolic reference."""
    bad: list[str] = []
    for pname, (prof, comps) in locks.items():
        if "extends" in prof or "include" in prof:
            bad.append(f"{pname}: profiles must not extend or include one another")
        for cname, c in comps.items():
            for k, v in c.items():
                if k not in ("reason", "note", "notes") and any(o != pname and f"profile:{o}" in v for o in PROFILES):
                    bad.append(f"{pname}/{cname}: {k} refers to another profile")
    return bad


def main(argv):
    if argv[:1] == ["manifest"]:
        out = pathlib.Path(argv[2])
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(manifest_from_tree(json.load(open(argv[1]))))
        return 0
    if argv[:1] == ["verify"]:
        hash_content = "--hash" in argv
        paths = [a for a in argv[1:] if not a.startswith("--")] or [PINS / f"{p}.lock" for p in PROFILES]
        rc = 0
        for p in paths:
            bad = check_lock(p, hash_content=hash_content)
            print(("FAIL " if bad else "ok   ") + str(p))
            for b in bad:
                print("   ", b)
            rc |= bool(bad)
        return rc
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
