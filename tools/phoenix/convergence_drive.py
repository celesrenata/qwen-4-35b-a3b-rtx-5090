#!/usr/bin/env python3
"""FOXFIRE CONVERGENCE cell drivers (breakout_drive.py stays the driver of generate, serve-bench and serve-regress; this file adds what BREAKOUT had no cell for):
  convergence_drive.py serve-occ --cell-id ID --out DIR --target-context N --max-new M --levels L --repeats R [--variant NAME:OPS ...] -- SERVER COMMAND
      occ_load.py (occupied-context concurrency bursts) against a fresh server per arm: the base arm is the cell's own server command (DIR/<base>), a variant is the same command with the
      `set:`/`add:`/`del:` operations of breakout_drive.apply_ops (DIR/<variant>). Per arm: requests.json, server.stdout, report.json, outputs.json. DIR/runs.json records every command.
  convergence_drive.py e2e --cell-id ID --out DIR --bench BIN --pack PACK --routing FILE --layer L [--reps N --warmup N --seed S]
      the expert benchmark (BIN) with its dumps; DIR/runs.json holds the command. The float64 comparison is a CPU step after the window.
  convergence_drive.py exec --cell-id ID --out DIR -- PROGRAM ARGS   the program's stdout/stderr/return code as files; exits 0 whatever the program returned
serve-occ and e2e exit with the first non-zero return code, else 0. Nothing here classifies or judges a measurement."""
from __future__ import annotations
import argparse
import json
import pathlib
import subprocess
import sys
import time
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import breakout_drive as bd  # noqa: E402
def serve_occ(a, server: list[str]) -> int:
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    client = str(ROOT / "tools" / "wildfire" / "occ_load.py")
    arms = [("base", "")] + [(v.split(":", 1)[0], v.split(":", 1)[1]) for v in a.variant]
    cmds, rc_first = {}, 0
    for name, ops in arms:
        d = out / name
        argv = apply_ops_levels(server, ops)
        levels = a.levels if ops.find("levels=") < 0 else ops.split("levels=")[1].split(";")[0]
        cmd = [sys.executable, client, "--target-context", str(a.target_context), "--max-new", str(a.max_new), "--base-url", a.base_url, "--out", str(d), "--burst", "conc", "--levels", levels,
               "--repeats", str(a.repeats), "--seed", str(a.seed), "--workloads", str(ROOT / "results" / "wildfire" / "firebreak" / "workloads"), "--"] + argv
        t0 = time.time()
        rc = subprocess.run(cmd).returncode
        cmds[name] = {"argv": cmd, "returncode": rc, "wall_s": round(time.time() - t0, 3), "out": str(d), "levels": levels, "ops": ops}
        if rc != 0 and not rc_first:
            rc_first = rc                       # a later arm still runs: arms are independent measurements (a server that does not fit says so in its own evidence)
    (out / "runs.json").write_text(json.dumps({"schema": "convergence-runs-v1", "mode": "serve-occ", "cell": a.cell_id, "out_dir": str(out), "arms": [x[0] for x in arms], "commands": cmds}, indent=1, sort_keys=True) + "\n")
    return rc_first
def apply_ops_levels(server: list[str], ops: str) -> list[str]:
    """breakout_drive.apply_ops; a `levels=..` operation names the burst levels of the arm (client side) and is not a server operation."""
    return bd.apply_ops(server, ";".join(o for o in ops.split(";") if o and not o.startswith("levels=")))
def e2e(a) -> int:
    """The expert benchmark alone (arms 1 DP4A, 2 INT8 MMQ, 3 native NVFP4) with its outputs and activations dumped under DIR. The float64 comparison is NOT run here: the reference of M = 4,096 tokens is minutes
    of CPU, so it runs after the window on the Gremlins with parallel workers (convergence_e2e_report.py), over exactly these files and the same pack blobs."""
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    res = out / "expert_e2e.json"
    routing = a.routing if pathlib.Path(a.routing).is_absolute() else str(ROOT / a.routing)
    bench = [a.bench, "--pack", a.pack, "--routing", routing, "--out-json", str(res), "--out-dir", str(out), "--layer", str(a.layer), "--arms", "1,2,3", "--reps", str(a.reps), "--warmup", str(a.warmup),
             "--seed", str(a.seed)]
    t0 = time.time()
    rc = subprocess.run(bench).returncode
    (out / "runs.json").write_text(json.dumps({"schema": "convergence-runs-v1", "mode": "e2e", "cell": a.cell_id, "out_dir": str(out), "layer": a.layer, "routing": routing,
                                               "commands": {"bench": {"argv": bench, "returncode": rc, "wall_s": round(time.time() - t0, 3)}}}, indent=1, sort_keys=True) + "\n")
    return rc
def run_exec(a, cmd: list[str]) -> int:
    """One program whose exit code is part of the evidence (a GPU test, the pack comparison): stdout and stderr to DIR/exec.stdout and DIR/exec.stderr, the return code to DIR/runs.json. Exits 0
    whatever the program returned (a test that fails is a finding the validator records; the guard's own return code means the DRIVER ran), 2 when the program could not be started."""
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    try:
        with open(out / "exec.stdout", "wb") as so, open(out / "exec.stderr", "wb") as se:
            rc = subprocess.run(cmd, stdout=so, stderr=se).returncode
    except OSError as e:
        (out / "exec.stderr").write_text(f"{type(e).__name__}: {e}\n")
        (out / "exec.stdout").write_text("")
        rc = None
    (out / "runs.json").write_text(json.dumps({"schema": "convergence-runs-v1", "mode": "exec", "cell": a.cell_id, "out_dir": str(out), "commands": {"exec": {"argv": cmd, "returncode": rc, "wall_s": round(time.time() - t0, 3)}}},
                                              indent=1, sort_keys=True) + "\n")
    return 0 if rc is not None else 2
def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    tail = argv[argv.index("--") + 1:] if "--" in argv else []
    head = argv[:argv.index("--")] if "--" in argv else argv
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve-occ")
    s.add_argument("--cell-id", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--target-context", type=int, required=True)
    s.add_argument("--max-new", type=int, default=512)
    s.add_argument("--levels", required=True)
    s.add_argument("--repeats", type=int, default=2)
    s.add_argument("--seed", type=int, default=20260101)
    s.add_argument("--base-url", default="http://127.0.0.1:18190")
    s.add_argument("--variant", action="append", default=[])
    x = sub.add_parser("exec")
    x.add_argument("--cell-id", required=True)
    x.add_argument("--out", required=True)
    e = sub.add_parser("e2e")
    e.add_argument("--cell-id", required=True)
    e.add_argument("--out", required=True)
    e.add_argument("--bench", required=True)
    e.add_argument("--pack", required=True)
    e.add_argument("--routing", required=True)
    e.add_argument("--layer", type=int, required=True)
    e.add_argument("--reps", type=int, default=20)
    e.add_argument("--warmup", type=int, default=5)
    e.add_argument("--seed", type=int, default=1)
    a = ap.parse_args(head)
    if a.cmd == "serve-occ":
        if not tail:
            print("convergence_drive serve-occ: the server command goes after `--`", file=sys.stderr)
            return 2
        return serve_occ(a, tail)
    if a.cmd == "exec":
        if not tail:
            print("convergence_drive exec: the program goes after `--`", file=sys.stderr)
            return 2
        return run_exec(a, tail)
    return e2e(a)
if __name__ == "__main__":
    sys.exit(main())
