#!/usr/bin/env python3
"""Feeds one `--serve` protocol request to an engine on stdin (the teacher-forced correctness cells of results/wildfire/overdrive2/correctness-cells.json).
No controller step can supply stdin, and the forced ids (7,791 of them) are an input file, not a command-line argument, so this driver builds the line:
    GEN 1 temperature=0 score=N score_top=K ppl_t=W <ids>      followed by QUIT
  serve_stdin.py --gen "GEN 1 temperature=0 score=7662 score_top=256 ppl_t=1" --ids-file FILE --out-dir DIR [--timeout S] -- ENGINE ARGS...
Writes DIR/serve.stdout, DIR/serve.stderr and DIR/serve_stdin.json (SHA-256 of the line and of the ids, return code, `ERR` lines). The engine writes its
rows to the --ppl-out path given in ENGINE ARGS. Exit: the engine's return code; 3 when the engine printed an `ERR` line (a refused request exits 0 in the
engine); 124 on timeout (the engine process group is killed); 2 on bad usage. Starts nothing but the command it is given."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import pathlib
import signal
import subprocess
import sys


def build_line(gen: str, ids_text: str) -> str:
    ids = ids_text.strip()
    if not gen.startswith("GEN ") or not ids or "\n" in gen or "\n" in ids:
        raise ValueError("--gen must be one `GEN ...` line and the ids file must hold the ids")
    return f"{gen} {ids}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gen", required=True)
    ap.add_argument("--ids-file", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--timeout", type=float, default=120.0)
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    a = ap.parse_args(argv)
    cmd = a.cmd[1:] if a.cmd[:1] == ["--"] else a.cmd
    if not cmd:
        print("serve_stdin: no engine command after --", file=sys.stderr)
        return 2
    try:
        ids_text = pathlib.Path(a.ids_file).read_text()
        line = build_line(a.gen, ids_text)
    except (OSError, ValueError) as e:
        print(f"serve_stdin: {e}", file=sys.stderr)
        return 2
    out = pathlib.Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    payload = (line + "\nQUIT\n").encode()
    rc = 0
    with open(out / "serve.stdout", "wb") as so, open(out / "serve.stderr", "wb") as se:
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=so, stderr=se, start_new_session=True)
        try:
            p.communicate(payload, timeout=a.timeout)
            rc = p.returncode
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
            rc = 124
        except BrokenPipeError:
            p.wait()
            rc = p.returncode or 1
    err_lines = [ln for ln in (out / "serve.stdout").read_text(errors="replace").splitlines() if ln.startswith("ERR")]
    (out / "serve_stdin.json").write_text(json.dumps({
        "line_sha256": hashlib.sha256(line.encode()).hexdigest(), "gen": a.gen, "ids_file": a.ids_file,
        "ids_sha256": hashlib.sha256(ids_text.strip().encode()).hexdigest(), "n_ids": len(ids_text.strip().split(",")) if "," in ids_text else len(ids_text.split()),
        "returncode": rc, "err_lines": err_lines, "timeout_s": a.timeout}, indent=1, sort_keys=True) + "\n")
    if rc == 0 and err_lines:
        return 3
    return rc


if __name__ == "__main__":
    sys.exit(main())
