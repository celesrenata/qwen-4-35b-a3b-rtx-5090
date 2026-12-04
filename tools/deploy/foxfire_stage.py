#!/usr/bin/env python3
"""FIRST LIGHT staging: closure identity and read-only verification of what is staged on a host.

    foxfire_stage.py closure STORE_PATH [--out FILE]      closure manifest: one `narHash size path` line per store path in the runtime
                                                         closure (from `nix path-info -r --json`), sorted by path, and its SHA-256.
                                                         Needs the path in the local store; changes nothing.
    foxfire_stage.py verify MANIFEST [--root DIR] [--require-build] [--no-hash-pack]
                                                         compare the staged files with the expected identities. Read-only: it opens
                                                         files, hashes them, and prints a table. Exit 0 only when every expected
                                                         identity that is recorded matches (and, with --require-build, none is missing).

The manifest (`results/firstlight/stage-manifest.json`) separates what is already known (pack, profile, prompts, engine store path)
from what exists only after the build (binary SHA-256, closure SHA-256): those are `null` until `record-build` is run on the builder.
    foxfire_stage.py record-build MANIFEST STORE_PATH     fill the build identities of a manifest (builder side)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import subprocess
import sys


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(16 << 20), b""):
            h.update(block)
    return h.hexdigest()


def closure_lines(store_path: str, nix: str = "nix") -> list[str]:
    out = subprocess.run([nix, "path-info", "-r", "--json", store_path], capture_output=True, text=True, check=True).stdout
    info = json.loads(out)
    rows = info.items() if isinstance(info, dict) else ((i["path"], i) for i in info)
    return sorted(f"{v['narHash']} {v['narSize']} {p}" for p, v in rows)


def closure_text(lines: list[str]) -> tuple[str, str]:
    body = "\n".join(lines) + "\n"
    return body, hashlib.sha256(body.encode()).hexdigest()


def check(rows, name, expected, actual, required=True):
    if expected is None:
        rows.append((name, "not-recorded", "", "" if actual is None else str(actual)[:20]))
        return not required
    ok = expected == actual
    rows.append((name, "match" if ok else "MISMATCH", str(expected)[:20], str(actual)[:20]))
    return ok


def verify(manifest: dict, root: pathlib.Path | None, require_build: bool, hash_pack: bool = True) -> tuple[bool, list]:
    rows, ok = [], True
    def p(rel_or_abs):
        q = pathlib.Path(rel_or_abs)
        return q if q.is_absolute() or root is None else root / q
    pack = p(manifest["pack"]["path"])
    ok &= check(rows, "pack.bytes", manifest["pack"]["bytes"], pack.stat().st_size if pack.exists() else None)
    if hash_pack:
        ok &= check(rows, "pack.sha256", manifest["pack"]["sha256"], sha256_file(pack) if pack.exists() else None)
    for key in ("profile", "prompts"):
        f = p(manifest[key]["path"])
        ok &= check(rows, f"{key}.sha256", manifest[key]["sha256"], sha256_file(f) if f.exists() else None)
    eng = manifest["engine"]
    out = pathlib.Path(eng["out"])
    exe = out / "bin" / "basalt"
    ok &= check(rows, "engine.out_exists", True, out.is_dir())
    ok &= check(rows, "engine.bin_sha256", eng.get("bin_sha256"), sha256_file(exe) if exe.exists() else None, required=require_build)
    cl = eng.get("closure_sha256")
    if cl is not None:
        try:
            _, actual = closure_text(closure_lines(str(out)))
        except Exception:  # noqa: BLE001
            actual = None
        ok &= check(rows, "engine.closure_sha256", cl, actual)
    else:
        ok &= check(rows, "engine.closure_sha256", None, None, required=require_build)
    return bool(ok), rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("closure")
    c.add_argument("store_path")
    c.add_argument("--out")
    v = sub.add_parser("verify")
    v.add_argument("manifest")
    v.add_argument("--root")
    v.add_argument("--require-build", action="store_true")
    v.add_argument("--no-hash-pack", action="store_true")
    r = sub.add_parser("record-build")
    r.add_argument("manifest")
    r.add_argument("store_path")
    a = ap.parse_args(argv)
    if a.cmd == "closure":
        body, digest = closure_text(closure_lines(a.store_path))
        if a.out:
            pathlib.Path(a.out).write_text(body)
        print(f"closure {len(body.splitlines())} paths sha256={digest}")
        return 0
    if a.cmd == "record-build":
        m = json.loads(pathlib.Path(a.manifest).read_text())
        if a.store_path != m["engine"]["out"]:
            print(f"store path {a.store_path} is not the manifest's engine.out {m['engine']['out']}: the build is not the pinned one", file=sys.stderr)
            return 1
        _, digest = closure_text(closure_lines(a.store_path))
        m["engine"]["bin_sha256"] = sha256_file(pathlib.Path(a.store_path) / "bin" / "basalt")
        m["engine"]["closure_sha256"] = digest
        pathlib.Path(a.manifest).write_text(json.dumps(m, indent=1) + "\n")
        print(json.dumps(m["engine"], indent=1))
        return 0
    m = json.loads(pathlib.Path(a.manifest).read_text())
    ok, rows = verify(m, pathlib.Path(a.root) if a.root else None, a.require_build, not a.no_hash_pack)
    for name, status, exp, act in rows:
        print(f"{status:13} {name:24} expected={exp:20} actual={act}")
    print("STAGING OK" if ok else "STAGING NOT OK")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
