#!/usr/bin/env python3
"""PHOENIX: run every generated Stage 1 engine command against FLIGHTCHECK's certified stub harness, READ-ONLY (CPU only; no benchmark framework of our own).
    FLIGHTCHECK_WT=<flightcheck worktree> stage1_certify_adapter.py [--commands commands.json] [--out result.json]
The harness is FLIGHTCHECK's `tests/wildfire/flightcheck/plan_runner.py` (Sandbox: stub engine wrappers, stub packs, sandbox env) and its certification record. It counts as certified only when
  1. plan_runner.py and stub_engine.py exist,
  2. no file under tests/wildfire/flightcheck or tools/wildfire is modified or untracked in that worktree (a dirty harness is work in progress, not a certified one),
  3. `results/wildfire/wildfire2/flightcheck/certification.json` is committed at HEAD and says all_ok and negatives_all_caught.
Otherwise it prints `NOT CERTIFIED: <reasons>` and exits 5, running nothing. When certified, every engine command runs in a temporary sandbox with ${FOXFIRE_ENGINE_BIN} and
${FOXFIRE_PACK} bound to the harness stub engine and stub pack; exit 0 only if every command exits 0.
Read-only guarantees: git is called with GIT_OPTIONAL_LOCKS=0 and only status/cat-file/show/rev-parse; Python bytecode writing is disabled before the harness is imported; the sandbox is a
tempdir outside the worktree. Exit: 0 all commands certified, 5 NOT CERTIFIED or a command failed against the stub, 2 usage."""
from __future__ import annotations
import argparse
import json
import os
import pathlib
import subprocess
import sys
import tempfile

HARNESS_DIR = "tests/wildfire/flightcheck"
HARNESS_FILES = ("plan_runner.py", "stub_engine.py")
WATCHED = (HARNESS_DIR, "tools/wildfire")
CERT_RECORD = "results/wildfire/wildfire2/flightcheck/certification.json"
STEP_TIMEOUT_S = 120


def _git(wt: pathlib.Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(wt), *args], capture_output=True, text=True, env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"})


def harness_state(wt: pathlib.Path) -> tuple[bool, list[str]]:
    """-> (certified, reasons it is not). Reads the worktree only."""
    wt = pathlib.Path(wt)
    why: list[str] = []
    if not wt.is_dir():
        return False, [f"FLIGHTCHECK worktree {wt} does not exist"]
    for f in HARNESS_FILES:
        if not (wt / HARNESS_DIR / f).is_file():
            why.append(f"{HARNESS_DIR}/{f} is missing")
    head = _git(wt, "rev-parse", "HEAD")
    if head.returncode != 0:
        return False, why + ["not a git worktree (no committed certification can exist)"]
    st = _git(wt, "status", "--porcelain", "--", *WATCHED)
    dirty = [ln for ln in st.stdout.splitlines() if ln.strip()]
    if dirty:
        why.append(f"{len(dirty)} uncommitted harness or tools/wildfire path(s), e.g. {dirty[0].strip()}")
    rec = _git(wt, "show", f"HEAD:{CERT_RECORD}")
    if rec.returncode != 0:
        why.append(f"{CERT_RECORD} is not committed at HEAD {head.stdout.strip()[:8]}")
    else:
        try:
            cert = json.loads(rec.stdout)
        except ValueError:
            cert = {}
            why.append(f"{CERT_RECORD} at HEAD is not valid JSON")
        if cert and not (cert.get("all_ok") is True and cert.get("negatives_all_caught") is True):
            why.append(f"{CERT_RECORD} at HEAD does not say all_ok and negatives_all_caught")
        if not cert and rec.stdout.strip() == "":
            why.append(f"{CERT_RECORD} at HEAD is empty")
    return not why, why


def _bind(arg: str, env: dict) -> str:
    for k, v in env.items():
        arg = arg.replace("${" + k + "}", v)
    return arg


def run_commands(wt: pathlib.Path, commands: list[dict]) -> list[dict]:
    """Run the engine commands against the harness stub. Only called for a certified harness."""
    sys.dont_write_bytecode = True
    hd = str(pathlib.Path(wt) / HARNESS_DIR)
    sys.path.insert(0, hd)
    try:
        import plan_runner as pr  # the harness's own module; read from the worktree, never written
        results = []
        with tempfile.TemporaryDirectory(prefix="ph-stage1-stub-") as td:
            sb = pr.Sandbox(pathlib.Path(td))
            try:
                for c in commands:
                    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", **sb.env, **{k: _bind(v, sb.env) for k, v in (c.get("env") or {}).items() if k != "FOXFIRE_PACK"}}
                    argv = [_bind(a, sb.env) for a in c["argv"]]
                    try:
                        p = subprocess.run(argv, cwd=td, env=env, capture_output=True, text=True, timeout=STEP_TIMEOUT_S)
                        rc, tail = p.returncode, (p.stdout + p.stderr)[-300:]
                    except (OSError, subprocess.TimeoutExpired) as e:
                        rc, tail = 126, f"{type(e).__name__}: {e}"
                    results.append({"id": c["id"], "returncode": rc, "ok": rc == 0, "tail": tail})
            finally:
                if hasattr(sb, "cleanup"):
                    sb.cleanup()
        return results
    finally:
        if hd in sys.path:
            sys.path.remove(hd)
        sys.modules.pop("plan_runner", None)


def certify(wt: str | pathlib.Path | None, commands: list[dict]) -> dict:
    """The result record the authorization generator embeds. status: CERTIFIED | NOT CERTIFIED | STUB FAILED."""
    engine = [c for c in commands if c.get("kind", "engine") == "engine"]
    skipped = [c["id"] for c in commands if c.get("kind", "engine") != "engine"]
    out = {"harness": str(wt) if wt else None, "commands_total": len(engine), "host_steps_not_run": skipped, "results": []}
    if not wt:
        return {**out, "status": "NOT CERTIFIED", "certified": False, "reasons": ["FLIGHTCHECK_WT is not set; no harness to run the commands against"], "all_passed": False}
    ok, why = harness_state(pathlib.Path(wt))
    if not ok:
        return {**out, "status": "NOT CERTIFIED", "certified": False, "reasons": why, "all_passed": False}
    res = run_commands(pathlib.Path(wt), engine)
    allp = bool(res) and all(r["ok"] for r in res) and len(res) == len(engine)
    return {**out, "status": "CERTIFIED" if allp else "STUB FAILED", "certified": True, "reasons": [] if allp else [r["id"] for r in res if not r["ok"]], "results": res, "all_passed": allp}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--commands", help="JSON list of {id, argv, env, kind}; default: the generated Stage 1 commands")
    ap.add_argument("--out")
    ap.add_argument("--flightcheck-wt", default=os.environ.get("FLIGHTCHECK_WT"))
    a = ap.parse_args(argv)
    if a.commands:
        commands = json.loads(pathlib.Path(a.commands).read_text())
    else:
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
        import gen_stage1_authorization as ga
        commands = ga.build_commands(ga.load_plan(ga.ROOT))
    res = certify(a.flightcheck_wt, commands)
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
    if res["status"] == "NOT CERTIFIED":
        print("NOT CERTIFIED: " + "; ".join(res["reasons"]))
        return 5
    print(f"{res['status']}: {sum(r['ok'] for r in res['results'])}/{res['commands_total']} commands exit 0 against the stub")
    return 0 if res["all_passed"] else 5


if __name__ == "__main__":
    raise SystemExit(main())
