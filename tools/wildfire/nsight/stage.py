#!/usr/bin/env python3
"""X-RAY staging manifest for the pinned Nsight tools: results/wildfire/nsight/stage-manifest.json (separate from the FIRST LIGHT manifest, which is untouched).
    stage.py record PATH_INFO_JSON CLOSURE_STORE_PATH NSYS_STORE_PATH NCU_STORE_PATH --versions NSYS_VER NCU_VER [--out MANIFEST] [--lock pins/nsight.lock]
        PATH_INFO_JSON is the output of `nix path-info -r --json CLOSURE_STORE_PATH` taken on the builder. Records out paths, NAR hashes and the closure
        identity (same `narHash size path` lines and SHA-256 as tools/deploy/foxfire_stage.py).
    stage.py verify MANIFEST [--check-store]
        read-only: the three out paths and their binaries exist on this host; with --check-store the closure is re-derived with `nix path-info -r` and compared.
Nothing here runs a CUDA program or the profilers' GPU modes."""
from __future__ import annotations
import argparse
import json
import pathlib
import sys
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools" / "deploy"))
import foxfire_stage as fs  # noqa: E402
def lines_from_info(info: dict) -> list[str]:
    return sorted(f"{v['narHash']} {v['narSize']} {p}" for p, v in info.items())
def record(info: dict, closure: str, nsys: str, ncu: str, versions: tuple[str, str]) -> dict:
    lines = lines_from_info(info)
    _, digest = fs.closure_text(lines)
    for p in (closure, nsys, ncu):
        if p not in info:
            raise SystemExit(f"{p} is not in the closure info")
    return {"version": 1, "purpose": "WILDFIRE X-RAY pinned Nsight tools (CUDA 13.3 package set, nixpkgs 2786a2a7); separate from the FIRST LIGHT stage manifest",
            "nixpkgs": "2786a2a72088ecf32aea5b3ec52099e6a7cff78f", "flake_outputs": ["nsight-systems", "nsight-compute", "nsight-closure"],
            "closure": {"out": closure, "nar_hash": info[closure]["narHash"], "paths": len(lines), "closure_sha256": digest},
            "nsight_systems": {"out": nsys, "nar_hash": info[nsys]["narHash"], "package_version": nsys.rsplit("-", 1)[-1], "reported_version": versions[0],
                               "binary": "bin/nsys"},
            "nsight_compute": {"out": ncu, "nar_hash": info[ncu]["narHash"], "package_version": ncu.rsplit("-", 1)[-1], "reported_version": versions[1],
                               "binary": "bin/ncu"},
            "not_used": "CUDA 13.5 packages (nsight_systems 2026.5.2.323, nsight_compute 2026.4.0.10): the control engine is CUDA 13.3"}
def lock_text(m: dict) -> str:
    c, s, k = m["closure"], m["nsight_systems"], m["nsight_compute"]
    return "\n".join([
        "# WILDFIRE X-RAY dependency profile: nsight", "# Pinned Nsight tools, built from nixpkgs 2786a2a7 (cudaPackages_13_3) on the builder. Nothing tracks a branch.",
        "[profile]", "name=nsight", "flake_outputs=nsight-systems,nsight-compute,nsight-closure", f"nixpkgs={m['nixpkgs']}",
        "[component.nsight_systems]", f"out={s['out']}", f"nar_hash={s['nar_hash']}", f"package_version={s['package_version']}", f"reported_version={s['reported_version']}",
        "[component.nsight_compute]", f"out={k['out']}", f"nar_hash={k['nar_hash']}", f"package_version={k['package_version']}", f"reported_version={k['reported_version']}",
        "[component.closure]", f"out={c['out']}", f"nar_hash={c['nar_hash']}", f"paths={c['paths']}", f"closure_sha256={c['closure_sha256']}",
        "[not_used]", "cuda_13_5=nsight_systems 2026.5.2.323, nsight_compute 2026.4.0.10 (control engine is CUDA 13.3)", ""])
def verify(m: dict, check_store: bool) -> list[str]:
    problems = []
    for key in ("closure", "nsight_systems", "nsight_compute"):
        p = pathlib.Path(m[key]["out"])
        if not p.exists():
            problems.append(f"{key}: {p} not present on this host")
        elif "binary" in m[key] and not (p / m[key]["binary"]).exists():
            problems.append(f"{key}: {p / m[key]['binary']} missing")
    if check_store and not problems:
        _, digest = fs.closure_text(fs.closure_lines(m["closure"]["out"]))
        if digest != m["closure"]["closure_sha256"]:
            problems.append("closure sha256 differs from the manifest")
    return problems
def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("record")
    r.add_argument("info")
    r.add_argument("closure")
    r.add_argument("nsys")
    r.add_argument("ncu")
    r.add_argument("--versions", nargs=2, required=True)
    r.add_argument("--out", default=str(ROOT / "results/wildfire/nsight/stage-manifest.json"))
    r.add_argument("--lock", default=str(ROOT / "pins/nsight.lock"))
    v = sub.add_parser("verify")
    v.add_argument("manifest")
    v.add_argument("--check-store", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "record":
        m = record(json.loads(pathlib.Path(a.info).read_text()), a.closure, a.nsys, a.ncu, tuple(a.versions))
        pathlib.Path(a.out).write_text(json.dumps(m, indent=1, sort_keys=True) + "\n")
        pathlib.Path(a.lock).write_text(lock_text(m))
        print(json.dumps(m["closure"], indent=1))
        return 0
    problems = verify(json.loads(pathlib.Path(a.manifest).read_text()), a.check_store)
    for p in problems:
        print("MISMATCH", p)
    print("STAGING OK" if not problems else "STAGING NOT OK")
    return 1 if problems else 0
if __name__ == "__main__":
    sys.exit(main())
