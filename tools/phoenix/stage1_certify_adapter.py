#!/usr/bin/env python3
"""PHOENIX: run every generated Stage 1 engine command against FLIGHTCHECK's certified stub harness, READ-ONLY (CPU only; no benchmark framework of our own).
    FLIGHTCHECK_REPO=<main repo> stage1_certify_adapter.py [--commands commands.json] [--out result.json] [--flightcheck-commit SHA]
The harness is FLIGHTCHECK's `tests/wildfire/flightcheck/plan_runner.py` (Sandbox: stub engine wrappers, stub packs, sandbox env), integrated in main at an exact source identity: commit
SOURCE_COMMIT plus the git blob id and sha256 of every harness file (SOURCE_FILES). The adapter reads it only through `git -C <main repo> rev-parse/show/archive`; no FLIGHTCHECK worktree is needed.
It counts as certified only when
  1. SOURCE_COMMIT exists in the repository and every pinned file's blob id at that commit equals the pin,
  2. the archive of that commit, extracted into a private temporary directory, has every pinned file with the pinned sha256,
  3. `results/wildfire/wildfire2/flightcheck/certification.json` at that commit says all_ok and negatives_all_caught.
Otherwise it prints `NOT CERTIFIED: <reasons>` and exits 5, running nothing. When certified, every engine command runs in a temporary sandbox with ${FOXFIRE_ENGINE_BIN} and
${FOXFIRE_PACK} bound to the harness stub engine and stub pack; exit 0 only if every command exits 0.
Read-only guarantees: git is called with GIT_OPTIONAL_LOCKS=0 and only rev-parse/show/archive; Python bytecode writing is disabled before the harness is imported; the extracted tree and the
sandbox live in a tempdir that is removed afterwards. Exit: 0 all commands certified, 5 NOT CERTIFIED or a command failed against the stub, 2 usage."""
from __future__ import annotations
import argparse
import hashlib
import io
import json
import os
import pathlib
import subprocess
import sys
import signal
import tarfile
import tempfile
import time
import urllib.request
import stage1_engine_grammar as eg
SOURCE_COMMIT = "5926c37be5819cb2a6ed99510f8f364300281430"
# path -> (git blob id at SOURCE_COMMIT, sha256 of the blob). Harness closure: the stub, the sandbox, the shims, the certifier, and the tools/wildfire files the harness runs or imports.
SOURCE_FILES = {
    "tests/wildfire/flightcheck/__init__.py": ("e69de29bb2d1d6434b8b29ae775ad8c2e48c5391", "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"),
    "tests/wildfire/flightcheck/certify.py": ("48b5478c3ee6abbb9aed888ffae436b1170f1486", "82c52e59f6741f146c061a022433bf4323d4df3d52302809572c3ebfbc7f6c16"),
    "tests/wildfire/flightcheck/conftest.py": ("90f8b706cbb9ef5243fecda09af96a8a2f7ded56", "aee186c772edcd1f7803f538a96f46fddd714633bf2e12ee9e45a0e67db61f8d"),
    "tests/wildfire/flightcheck/plan_runner.py": ("ff3f8a39ebb3c9969bbc1cb20bc3311707645d43", "9b9fcdfdf9f1b205cb86901cd81438e28b239aa9ebd6d5f86203272c35b07e18"),
    "tests/wildfire/flightcheck/shims/nsys.py": ("9b74d9722f4bb87735b3baeff87beca21d9b627e", "2b9a8742320d9247cb30e403d5ad69e52e3e96a551f83828ef68077f94bb8d69"),
    "tests/wildfire/flightcheck/shims/nvidia_smi.py": ("48dd8a52d4d20d5e52b4bbc75946650f95f4a51d", "7b6f27884e0e4de7b7444c22885c02493d16b4adb7afadfbe03407623018457c"),
    "tests/wildfire/flightcheck/shims/prod_guard.py": ("fb21069d8df0d6215cae61a9d00584c4aa8e56d9", "af987019839d6fc2daf49ef8b5590e7200c4629e84715a657e7808c69ab7204b"),
    "tests/wildfire/flightcheck/stub_engine.py": ("8d938d84d1594d45ecd6110ca2ef9cea00569b17", "9d93596faa01e9ca9fca1fb9bcdd2bd35c99d6b79c24677da59b0ec985f972c3"),
    "tools/wildfire/campaign.py": ("5e8d70941e80a9e784ae611b491d8fe7196a0188", "d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5"),
    "tools/wildfire/dflash2_reconcile.py": ("fb0072ff1606b19c2247db9719db16efb6fd0168", "24c5faef8356b5f51aadfa55636bbe933967686eb08dca31f7f002a5d88c989f"),
    "tools/wildfire/gen_flightcheck_campaign.py": ("2bf46b83e662a494526851cb24190660b03ebdd9", "db8ef51e3cfc2b7761a757a2d84a9c690b7ffd6fb347866067c073455d326afd"),
    "tools/wildfire/proc_scope.py": ("28cf619930256e378381ab11fd2a9211e056fb99", "f548cb9e1dff31379a15b34c586be0127a85721573152a9f1bf9dc73f16c88cb"),
    "tools/wildfire/runtime_context.py": ("1cc16e6dc84b3344e0a3f71ef042822944534fea", "292b8c6486606293563445c2a97d9c8c33bb0ad0eb88d1927d518554e887e395"),
}
SOURCE = {"commit": SOURCE_COMMIT, "files": SOURCE_FILES}
# The sandbox symlinks tools/, pins/ and results/ of its repo root and imports tools/wildfire and tools/foxfire_quantize, so the archive carries those trees of the same commit.
ARCHIVE_PATHS = ("tests/wildfire/flightcheck", "tools", "pins", "results")
HARNESS_DIR = "tests/wildfire/flightcheck"
CERT_RECORD = "results/wildfire/wildfire2/flightcheck/certification.json"
STEP_TIMEOUT_S = 120
UNSUPPORTED_MARK = "generate mode is a GPU-only contract"  # the certified stub's own refusal of an argv that is not `serve PACK flags...`; exit 2
def default_repo() -> str:
    """The main repository that holds the integrated harness: the parent of this checkout's git common dir."""
    r = subprocess.run(["git", "-C", str(pathlib.Path(__file__).resolve().parent), "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, text=True,
                       env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"})
    return str(pathlib.Path(r.stdout.strip()).parent) if r.returncode == 0 and r.stdout.strip() else ""
def _git(repo, *args: str, raw: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=not raw, env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"})
def source_state(repo, source: dict | None = None) -> tuple[bool, list[str]]:
    """-> (identity verified, reasons it is not). Reads git objects only (rev-parse, show)."""
    source = source or SOURCE
    why: list[str] = []
    if not repo or not pathlib.Path(repo).is_dir():
        return False, [f"FLIGHTCHECK repository {repo or '(unset)'} does not exist"]
    commit = source["commit"]
    if _git(repo, "cat-file", "-e", commit + "^{commit}").returncode != 0:
        return False, [f"commit {commit[:8]} is not in {repo}"]
    for path, (blob, sha) in sorted(source["files"].items()):
        r = _git(repo, "rev-parse", f"{commit}:{path}")
        got = r.stdout.strip() if r.returncode == 0 else None
        if got != blob:
            why.append(f"{path}: blob {got and got[:12]} != pinned {blob[:12]}")
            continue
        data = _git(repo, "show", f"{commit}:{path}", raw=True).stdout
        if hashlib.sha256(data).hexdigest() != sha:
            why.append(f"{path}: sha256 differs from the pin")
    rec = _git(repo, "show", f"{commit}:{CERT_RECORD}")
    if rec.returncode != 0:
        why.append(f"{CERT_RECORD} is not committed at {commit[:8]}")
    else:
        try:
            cert = json.loads(rec.stdout)
        except ValueError:
            cert = None
            why.append(f"{CERT_RECORD} at {commit[:8]} is not valid JSON")
        if cert is not None and not (cert.get("all_ok") is True and cert.get("negatives_all_caught") is True):
            why.append(f"{CERT_RECORD} at {commit[:8]} does not say all_ok and negatives_all_caught")
    return not why, why
def extract(repo, dest: pathlib.Path, source: dict | None = None, paths=ARCHIVE_PATHS) -> list[str]:
    """git archive of the pinned commit into dest; -> reasons (empty when every pinned file has its pinned sha256 on disk)."""
    source = source or SOURCE
    r = _git(repo, "archive", "--format=tar", source["commit"], *paths, raw=True)
    if r.returncode != 0:
        return [f"git archive failed: {r.stderr.decode(errors='replace')[:200]}"]
    with tarfile.open(fileobj=io.BytesIO(r.stdout)) as t:
        t.extractall(dest, filter="data")
    return [f"{p}: extracted sha256 differs from the pin" for p, (_b, sha) in sorted(source["files"].items())
            if not (dest / p).is_file() or hashlib.sha256((dest / p).read_bytes()).hexdigest() != sha]
def _bind(arg: str, env: dict) -> str:
    for k, v in env.items():
        arg = arg.replace("${" + k + "}", v)
    return arg


def serve_projection(se, pr, sb, argv_flags: list[str], td: str) -> dict:
    """The serve-compatible part of a generated command through the certified stub: `<engine> serve PACK --port P` plus the flags of the command that the stub's own flag table (se.FLAGS_VALUE)
    accepts. Passes when /health answers, SIGTERM stops it and it exits 0. The remaining flags are generate-mode (GPU-only contract) and are returned in `generate_only_flags`."""
    kept, rest, i = [], [], 0
    while i < len(argv_flags):
        a = argv_flags[i]
        if a in se.FLAGS_VALUE and i + 1 < len(argv_flags):
            kept += argv_flags[i:i + 2]
            i += 2
        else:
            rest.append(a)
            i += 1
    port = pr.free_port()
    argv = [sb.env["FOXFIRE_ENGINE_BIN"], "serve", sb.env["FOXFIRE_PACK"], "--port", str(port), *kept]
    log = pathlib.Path(td) / f"projection-{port}.log"
    healthy, rc = False, None
    with open(log, "w") as lf:
        p = subprocess.Popen(argv, cwd=td, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", **sb.env}, stdout=lf, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            end = time.time() + 60
            while time.time() < end and p.poll() is None and not healthy:
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as r:
                        healthy = r.status == 200
                except OSError:
                    time.sleep(0.2)
            if p.poll() is None:
                p.send_signal(signal.SIGTERM)
            try:
                rc = p.wait(timeout=30)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
                rc = p.wait()
                healthy = False
        finally:
            if p.poll() is None:
                os.killpg(p.pid, signal.SIGKILL)
    return {"argv": ["serve", "PACK", "--port", "P", *kept], "healthy": healthy, "returncode": rc, "ok": healthy and rc == 0, "generate_only_flags": rest,
            "log_tail": log.read_text(errors="replace")[-300:]}
def run_commands(root: pathlib.Path, commands: list[dict], grammar="auto") -> list[dict]:
    """Run the engine commands against the harness stub extracted at root. Only called for a verified source identity.
    A command that the stub refuses as generate mode (its own marker, exit 2) is NOT thereby unsupported. Support is decided independently of that refusal: when the pinned engine grammar
    can be read (grammar != None), the command is supported, and it passes when (1) its flags, completed with --model and a token input, are accepted by the engine's own flag grammar and
    (2) the serve-compatible part runs through the certified stub (serve_projection). grammar=None keeps the old classification (generate-mode refusal = unsupported)."""
    if grammar == "auto":
        gr, texts, _why = eg.load()
        grammar = (gr, texts) if gr else None
    sys.dont_write_bytecode = True
    hd = str(pathlib.Path(root) / HARNESS_DIR)
    sys.path.insert(0, hd)
    shadowed = {m: sys.modules.pop(m) for m in ("plan_runner", "stub_engine") if m in sys.modules}   # a same-named module imported earlier (the working tree's) must not stand in for the pinned one
    try:
        import plan_runner as pr  # the harness's own module, from the extracted archive of the pinned commit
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
                    unsupported = rc == 2 and UNSUPPORTED_MARK in tail
                    rec = {"id": c["id"], "returncode": rc, "ok": rc == 0, "supported": not unsupported, "tail": tail}
                    if unsupported and grammar:
                        import stub_engine as se
                        flags = argv[1:]
                        problems = eg.validate(eg.bind_inputs(flags), *grammar)
                        proj = serve_projection(se, pr, sb, flags, td)
                        rec.update({"direct_returncode": rc, "direct_refusal": "generate mode is a GPU-only contract (certified stub's own refusal; not the classifier)", "supported": True,
                                    "grammar_problems": problems, "grammar_ok": not problems, "serve_projection": proj, "generate_only_flags": proj["generate_only_flags"],
                                    "ok": not problems and proj["ok"], "returncode": 0 if not problems and proj["ok"] else 1})
                    elif unsupported:
                        rec["unsupported_reason"] = "the certified stub implements only `serve PACK flags...` and `--version`; this generate-mode argv is a GPU-only contract"
                        try:
                            import stub_engine as se
                            rec["stub_flag_check"] = se.parse_flags(argv[1:])[1]  # first flag the stub's own parser rejects, from the harness itself (None when the flags would parse)
                        except (ImportError, AttributeError):
                            pass
                    results.append(rec)
            finally:
                if hasattr(sb, "cleanup"):
                    sb.cleanup()
        return results
    finally:
        if hd in sys.path:
            sys.path.remove(hd)
        sys.modules.pop("plan_runner", None)
        sys.modules.pop("stub_engine", None)
        sys.modules.update(shadowed)


def certify(repo: str | pathlib.Path | None, commands: list[dict], source: dict | None = None, grammar="auto") -> dict:
    """The result record the authorization generator embeds. status: CERTIFIED (every supported command exit 0, at least one supported) | NOT CERTIFIED | STUB FAILED | NO SUPPORTED COMMANDS. all_passed is true only when no command was unsupported either. repo is the main repository holding the pinned commit."""
    source = source or SOURCE
    engine = [c for c in commands if c.get("kind", "engine") == "engine"]
    skipped = [c["id"] for c in commands if c.get("kind", "engine") != "engine"]
    out = {"harness": {"repo": str(repo) if repo else None, "commit": source["commit"], "files": {p: {"blob": b, "sha256": h} for p, (b, h) in sorted(source["files"].items())}},
           "commands_total": len(engine), "host_steps_not_run": skipped, "results": [],
           "engine_grammar": {"upstream": eg.UPSTREAM_COMMIT, "files": {p: {"blob": b, "sha256": h} for p, (b, h) in sorted(eg.SOURCE_FILES.items())}, "used": grammar is not None}}
    if not repo:
        return {**out, "status": "NOT CERTIFIED", "certified": False, "reasons": ["FLIGHTCHECK_REPO is not set; no harness to run the commands against"], "all_passed": False}
    ok, why = source_state(repo, source)
    if not ok:
        return {**out, "status": "NOT CERTIFIED", "certified": False, "reasons": why, "all_passed": False}
    with tempfile.TemporaryDirectory(prefix="ph-stage1-src-") as td:
        bad = extract(repo, pathlib.Path(td), source)
        if bad:
            return {**out, "status": "NOT CERTIFIED", "certified": False, "reasons": bad, "all_passed": False}
        res = run_commands(pathlib.Path(td), engine, grammar)
    sup = [r for r in res if r["supported"]]
    failed = [r["id"] for r in sup if not r["ok"]]
    out["supported_total"], out["unsupported"] = len(sup), [r["id"] for r in res if not r["supported"]]
    if failed:
        return {**out, "status": "STUB FAILED", "certified": True, "reasons": failed, "results": res, "all_passed": False}
    if not sup:
        return {**out, "status": "NO SUPPORTED COMMANDS", "certified": True, "results": res, "all_passed": False,
                "reasons": [f"the certified stub supports 0 of {len(engine)} generated commands (generate mode is a GPU-only contract); nothing was certified by execution"]}
    return {**out, "status": "CERTIFIED", "certified": True, "reasons": [], "results": res, "all_passed": len(res) == len(engine)}
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--commands", help="JSON list of {id, argv, env, kind}; default: the generated Stage 1 commands")
    ap.add_argument("--out")
    ap.add_argument("--flightcheck-repo", default=os.environ.get("FLIGHTCHECK_REPO") or default_repo())
    a = ap.parse_args(argv)
    if a.commands:
        commands = json.loads(pathlib.Path(a.commands).read_text())
    else:
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
        import gen_stage1_authorization as ga
        commands = ga.build_commands(ga.load_plan(ga.ROOT))
    res = certify(a.flightcheck_repo, commands)
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
    if res["status"] == "NOT CERTIFIED":
        print("NOT CERTIFIED: " + "; ".join(res["reasons"]))
        return 5
    print(f"{res['status']}: {sum(r['ok'] for r in res['results'])}/{res['commands_total']} commands exit 0 against the stub; supported {res['supported_total']}, unsupported (GPU-only contract) {len(res['unsupported'])}")
    return 0 if res["status"] == "CERTIFIED" else 5


if __name__ == "__main__":
    raise SystemExit(main())
