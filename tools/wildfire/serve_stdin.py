#!/usr/bin/env python3
"""Feeds one `--serve` protocol request to an engine on stdin (the teacher-forced and the free-running no-speculation cells of Campaign Q; no controller step can supply
stdin, and the forced ids, 7,791 of them, are an input file, not a command-line argument), so this driver builds the line:
    GEN 1 temperature=0 score=N score_top=K ppl_t=W <ids>        (teacher forced: one row per scored position goes to the engine's --ppl-out file)
    GEN 128 temperature=0 <ids>                                    (free running: the engine answers `T <id>` lines)
  serve_stdin.py --gen "GEN 1 temperature=0 score=7662 score_top=256 ppl_t=1" --ids-file FILE --out-dir DIR [--timeout S] [--require-done]
                 [--require-file PATH ...] [--require-ids N] -- ENGINE ARGS...
The stdin stays OPEN until the engine has answered with its DONE (or ERR) line, and only then QUIT is sent. The engine treats end of input as a lost client and cancels the
request in progress (protocol.cpp: stdin_lost), so a driver that writes the line, then QUIT and closes the pipe at once gets `DONE 0 <prompt> ... cancel`, no rows, exit 0:
Campaign Q window 1 (cq-w1-r1) ran both teacher-forced cells that way and got 0-byte outputs.
Writes DIR/serve.stdout, DIR/serve.stderr, DIR/ids.txt (the `T <id>` lines, comma separated) and DIR/serve_stdin.json (SHA-256 of the line and of the ids, return code, the DONE
line, `ERR` lines). Prints one summary line. Exit: the engine's return code; 3 when the engine printed an `ERR` line (a refused request exits 0 in the engine); 4 when a
requirement failed (--require-done: a DONE line whose finish is not `cancel`; --require-file: the file exists and is not empty; --require-ids N: exactly N `T` lines); 124 on
timeout (the engine process group is killed); 2 on bad usage. Starts nothing but the command it is given."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import pathlib
import signal
import subprocess
import sys
import threading
import time
def build_line(gen: str, ids_text: str) -> str:
    ids = ids_text.strip()
    if not gen.startswith("GEN ") or not ids or "\n" in gen or "\n" in ids:
        raise ValueError("--gen must be one `GEN ...` line and the ids file must hold the ids")
    return f"{gen} {ids}"
def done_finish(done_line: str | None) -> str | None:
    """The finish reason of `DONE <generated> <prompt> <prompt ms> <decode ms> <finish> ...`."""
    parts = (done_line or "").split()
    return parts[5] if len(parts) > 5 else None
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gen", required=True)
    ap.add_argument("--ids-file", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--timeout", type=float, default=120.0)
    ap.add_argument("--require-done", action="store_true", help="exit 4 unless the engine answered with a DONE line whose finish is not `cancel`")
    ap.add_argument("--require-file", action="append", default=[], help="exit 4 unless this file exists and is not empty after the engine exited 0")
    ap.add_argument("--require-ids", type=int, help="exit 4 unless the engine answered with exactly this many `T <id>` lines")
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
    answered = threading.Event()            # set by the first DONE or ERR line, or when the engine's stdout ends
    seen: dict = {"done": None, "err": [], "ids": []}
    def pump(stream, path):
        with open(path, "wb") as so:
            for raw in stream:
                so.write(raw)
                so.flush()
                text = raw.decode(errors="replace").rstrip("\n")
                if text.startswith("T ") and text[2:].strip().lstrip("-").isdigit():
                    seen["ids"].append(text[2:].strip())
                elif text.startswith("DONE"):
                    seen["done"] = seen["done"] or text
                    answered.set()
                elif text.startswith("ERR"):
                    seen["err"].append(text)
                    answered.set()
        answered.set()
    rc = 0
    deadline = time.monotonic() + a.timeout
    with open(out / "serve.stderr", "wb") as se:
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=se, start_new_session=True)
        reader = threading.Thread(target=pump, args=(p.stdout, out / "serve.stdout"), daemon=True)
        reader.start()
        try:
            try:
                p.stdin.write((line + "\n").encode())      # no QUIT and no close yet: end of input cancels a running request
                p.stdin.flush()
                while not answered.wait(0.2):
                    if p.poll() is not None or time.monotonic() > deadline:
                        break
                if time.monotonic() > deadline and not answered.is_set():
                    raise subprocess.TimeoutExpired(cmd, a.timeout)
                p.stdin.write(b"QUIT\n")
                p.stdin.close()
            except BrokenPipeError:
                pass
            p.wait(timeout=max(0.1, deadline - time.monotonic()))
            rc = p.returncode
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
            rc = 124
        reader.join(5)
    finish = done_finish(seen["done"])
    failures = []
    if rc == 0 and a.require_done and (seen["done"] is None or finish == "cancel"):
        failures.append("no DONE line" if seen["done"] is None else f"the request ended with finish={finish}: {seen['done']}")
    if rc == 0 and a.require_ids is not None and len(seen["ids"]) != a.require_ids:
        failures.append(f"{len(seen['ids'])} T lines, {a.require_ids} required")
    if rc == 0:
        for f in a.require_file:
            if not os.path.isfile(f) or os.path.getsize(f) == 0:
                failures.append(f"{f} is " + ("missing" if not os.path.isfile(f) else "empty"))
    (out / "ids.txt").write_text(",".join(seen["ids"]) + "\n" if seen["ids"] else "")
    (out / "serve_stdin.json").write_text(json.dumps({
        "line_sha256": hashlib.sha256(line.encode()).hexdigest(), "gen": a.gen, "ids_file": a.ids_file,
        "ids_sha256": hashlib.sha256(ids_text.strip().encode()).hexdigest(), "n_ids": len(ids_text.strip().split(",")) if "," in ids_text else len(ids_text.split()),
        "returncode": rc, "err_lines": seen["err"], "timeout_s": a.timeout, "done_line": seen["done"], "finish": finish, "generated_ids": len(seen["ids"]),
        "failures": failures}, indent=1, sort_keys=True) + "\n")
    print(f"serve_stdin: returncode={rc} finish={finish} generated_ids={len(seen['ids'])} err_lines={len(seen['err'])} failures={len(failures)}", flush=True)
    for f in failures:
        print(f"serve_stdin: required output missing: {f}", file=sys.stderr)
    if rc == 0 and seen["err"]:
        return 3
    if rc == 0 and failures:
        return 4
    return rc
if __name__ == "__main__":
    sys.exit(main())
