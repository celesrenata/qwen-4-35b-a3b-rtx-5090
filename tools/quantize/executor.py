"""Authorization-gated experiment executor (IGNITION section 7).

An experiment spec with `commands` is frozen into a plan: exact argv, cwd, environment, input hashes, dependency lock
hashes, resource expectations and write boundaries, all hashed into `plan_sha256`. Execution then follows one order:

    freeze -> preflight (no side effects) -> [GPU only] verify a scoped, unconsumed authorization for exactly this plan
    -> re-freeze and compare (drift refuses) -> consume the authorization -> run commands -> measurements, artifacts,
    ledger record -> on failure run rollback commands.

Nothing before the authorization check starts a subprocess, imports a CUDA library or writes outside `run_dir`.
`execute_cpu` runs with CUDA hidden (CUDA_VISIBLE_DEVICES empty). `execute_gpu` is the only entry that lets a command see a
GPU, and it is unreachable without a scoped authorization that names this experiment and this exact plan. An authorization
is consumed when used, so it covers one run of one experiment.

This module never imports torch, cuda or any GPU library.
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from typing import Any, Mapping

import foxfire_env  # noqa: F401
from foxfire_quantize import ledger

ROOT = ledger.REPO_ROOT
MEASURE_PREFIX = "FOXFIRE_MEASURE "
FORBIDDEN_TOKENS = ("esnixi", "omniroute", "inkling-2-mini-rtx-5090", "huggingface-cli upload", "git push", "hf upload")
REMOTE_LAUNCHERS = ("ssh", "scp", "rsync", "sshpass", "mosh")
PROD_PATH_PREFIXES = ("/etc/", "/var/lib/", "/nix/store/", "/run/")
# The one system location a plan may write to: the isolated FOXFIRE artifact hierarchy (decision D3). An output there is accepted
# only when it is also inside one of the plan's declared write_prefixes; nothing else under /var/lib is.
ALLOWED_SYSTEM_WRITE_ROOTS = ("/var/lib/foxfire/",)


class PlanError(ValueError):
    """The spec cannot be frozen or fails preflight; nothing was executed."""

    def __init__(self, problems):
        self.problems = list(problems)
        super().__init__("; ".join(self.problems))


class PlanDriftError(ledger.AuthorizationRequiredError):
    """The plan at execution differs from the one that was authorized."""


@dataclass(frozen=True)
class FrozenPlan:
    experiment_id: str
    backend: str                      # "cpu" | "gpu"
    authorization_step: str
    body: Mapping[str, Any]           # everything that the hash covers
    plan_sha256: str

    def to_json(self) -> str:
        return json.dumps({"experiment_id": self.experiment_id, "backend": self.backend, "authorization_step": self.authorization_step,
                           "plan_sha256": self.plan_sha256, **self.body}, indent=2, sort_keys=True)


def _sha256_file(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(16 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _tree_sha256(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    for f in sorted(x for x in p.rglob("*") if x.is_file()):
        h.update(str(f.relative_to(p)).encode() + b"\0" + _sha256_file(f).encode() + b"\n")
    return h.hexdigest()


def identity(p: pathlib.Path) -> dict[str, Any]:
    p = pathlib.Path(p)
    if p.is_file():
        return {"path": str(p), "kind": "file", "bytes": p.stat().st_size, "sha256": _sha256_file(p)}
    if p.is_dir():
        files = [x for x in p.rglob("*") if x.is_file()]
        return {"path": str(p), "kind": "tree", "files": len(files), "bytes": sum(x.stat().st_size for x in files), "sha256": _tree_sha256(p)}
    return {"path": str(p), "kind": "missing"}


def _canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str).encode()


def _resolve_exe(argv0: str, cwd: pathlib.Path) -> pathlib.Path | None:
    if os.sep in argv0:
        p = (cwd / argv0).resolve() if not os.path.isabs(argv0) else pathlib.Path(argv0)
        return p if p.exists() else None
    w = shutil.which(argv0)
    return pathlib.Path(w) if w else None


def _freeze_commands(cmds, label, problems, root, hash_inputs):
    out, seen = [], set()
    for i, c in enumerate(cmds):
        argv = c.get("argv") if isinstance(c, dict) else None
        cid = c.get("id") if isinstance(c, dict) else None
        if not cid or cid in seen:
            problems.append(f"{label}[{i}]: needs a unique id")
        seen.add(cid)
        if not isinstance(argv, list) or not argv or not all(isinstance(a, str) for a in argv):
            problems.append(f"{label}[{i}]: argv must be a non-empty list of strings (no shell)")
            continue
        cwd = pathlib.Path(c.get("cwd", "."))
        cwd = cwd if cwd.is_absolute() else (root / cwd)
        exe = _resolve_exe(argv[0], cwd)
        rec = {"id": cid, "argv": argv, "cwd": str(cwd), "env": dict(sorted((c.get("env") or {}).items())),
               "hermetic": bool(c.get("hermetic_env", False)),
               "timeout_s": int(c.get("timeout_s", 3600)), "outputs": list(c.get("outputs", [])),
               "executable": {"path": str(exe) if exe else None,
                              "sha256": _sha256_file(exe) if exe and exe.is_file() and hash_inputs else None}}
        # a wrapper (`fl_step.py ... -- ENGINE ...`) runs the program after `--`: it is part of the plan too
        if "--" in argv[:-1]:
            wrapped = _resolve_exe(argv[argv.index("--") + 1], cwd)
            rec["wrapped_executable"] = {"path": str(wrapped) if wrapped else None,
                                         "sha256": _sha256_file(wrapped) if wrapped and wrapped.is_file() and hash_inputs else None}
        out.append(rec)
    return out


def _expand(obj, variables: Mapping[str, str]):
    """Replace ${NAME} for declared variables only, recursively in strings, lists and dicts."""
    if isinstance(obj, str):
        for k, v in variables.items():
            obj = obj.replace("${" + k + "}", v)
        return obj
    if isinstance(obj, list):
        return [_expand(x, variables) for x in obj]
    if isinstance(obj, dict):
        return {k: _expand(v, variables) for k, v in obj.items()}
    return obj


def _abs(p, root: pathlib.Path):
    if not p:
        return p
    return str(pathlib.Path(p) if os.path.isabs(p) else root / p)


def freeze(spec: Mapping[str, Any], *, root: pathlib.Path = ROOT, hash_inputs: bool = True) -> FrozenPlan:
    """Resolve and hash everything that execution would use. Pure: no execution, no writes.
    `variables: [NAME, ...]` in the spec are read from the environment now and substituted for ${NAME}; their values are
    part of the plan, so a different environment is a different plan."""
    problems = []
    raw_spec = spec
    names = list(spec.get("variables", []) or [])
    variables = {n: os.environ[n] for n in names if n in os.environ}
    problems += [f"variable {n} is declared but not set" for n in names if n not in os.environ]
    if problems:
        raise PlanError(problems)
    spec = _expand(spec, variables)
    eid = spec.get("id")
    backend = spec.get("backend", "gpu")
    if not eid:
        problems.append("id: missing")
    if backend not in ("cpu", "gpu"):
        problems.append(f"backend: {backend!r} is not cpu or gpu")
    cmds = spec.get("commands")
    if not isinstance(cmds, list) or not cmds:
        raise NoFrozenCommandsError(f"experiment {eid!r} has no `commands`; nothing can be frozen or executed")
    frozen_cmds = _freeze_commands(cmds, "commands", problems, root, hash_inputs)
    frozen_rb = _freeze_commands(spec.get("rollback_commands", []) or [], "rollback_commands", problems, root, hash_inputs)
    inputs = []
    for item in spec.get("inputs", []):
        rec = dict(item)
        if item.get("kind") == "file":
            p = root / item["path"]
            rec.update(identity(p) if (p.exists() and hash_inputs) else {"kind": "file", "missing": not p.exists()})
        elif item.get("kind") == "tree":
            p = root / item["path"] if not os.path.isabs(item["path"]) else pathlib.Path(item["path"])
            rec.update(identity(p) if (p.exists() and hash_inputs) else {"kind": "tree", "missing": not p.exists()})
        inputs.append(rec)
    deps = {}
    for lock in spec.get("dependency_locks", []):
        p = root / lock
        deps[lock] = _sha256_file(p) if p.exists() else None
        if deps[lock] is None:
            problems.append(f"dependency lock {lock} missing")
    body = {
        "spec_sha256": hashlib.sha256(_canonical(raw_spec)).hexdigest(),
        "variables": variables,
        "commands": frozen_cmds,
        "rollback_commands": frozen_rb,
        "inputs": inputs,
        "dependency_locks": deps,
        "resources": dict(spec.get("budgets", {})),
        "boundaries": {"write_prefixes": list(spec.get("write_prefixes", [])), "run_dir": _abs(spec.get("run_dir"), root),
                       "target": spec.get("target", "local"), **({"ledger": _abs(spec["ledger"], root)} if spec.get("ledger") else {})},
        "acceptance": list(spec.get("acceptance", [])),
        "measurements": list(spec.get("measurements", [])),
        "python": sys.version.split()[0],
    }
    if problems:
        raise PlanError(problems)
    return FrozenPlan(str(eid), backend, str(spec.get("authorization_step", "")), body, hashlib.sha256(_canonical(body)).hexdigest())


def preflight(plan: FrozenPlan, *, root: pathlib.Path = ROOT) -> dict[str, Any]:
    """Checks with no side effects. Raises PlanError listing every failure."""
    problems = []
    b = plan.body
    if b["boundaries"]["target"] != "local":
        problems.append(f"target {b['boundaries']['target']!r}: only the local machine is supported; a remote or production host needs its own reviewed adapter")
    for c in b["commands"]:
        flat = " ".join(c["argv"] + [f"{k}={v}" for k, v in c["env"].items()] + [c["cwd"]] + c["outputs"]).lower()
        for t in FORBIDDEN_TOKENS:
            if t in flat:
                problems.append(f"{c['id']}: refers to forbidden target {t!r}")
        if os.path.basename(c["argv"][0]) in REMOTE_LAUNCHERS:
            problems.append(f"{c['id']}: remote launcher {c['argv'][0]!r} is not allowed")
        if c["executable"]["path"] is None:
            problems.append(f"{c['id']}: executable {c['argv'][0]!r} not found")
        if "wrapped_executable" in c and c["wrapped_executable"]["path"] is None:
            problems.append(f"{c['id']}: wrapped executable not found")
        if c.get("hermetic") and plan.backend == "gpu" and "PATH" not in c["env"]:
            problems.append(f"{c['id']}: a hermetic command must declare PATH")
        if plan.backend == "cpu" and c["env"].get("CUDA_VISIBLE_DEVICES", "") not in ("", "-1"):
            problems.append(f"{c['id']}: a CPU plan may not expose a GPU")
        for out in c["outputs"]:
            op = pathlib.Path(out)
            op = op if op.is_absolute() else (root / op)
            pref = [str(root / p) if not os.path.isabs(p) else p for p in b["boundaries"]["write_prefixes"]]
            in_allowed_root = str(op).startswith(ALLOWED_SYSTEM_WRITE_ROOTS) and any(str(op).startswith(p.rstrip("/") + "/") for p in pref)
            if str(op).startswith(PROD_PATH_PREFIXES) and not in_allowed_root:
                problems.append(f"{c['id']}: output {out} is in a system path")
            if pref and not any(str(op.resolve()).startswith(str(pathlib.Path(p).resolve())) for p in pref):
                problems.append(f"{c['id']}: output {out} is outside the declared write_prefixes")
            if op.exists():
                problems.append(f"{c['id']}: output {out} already exists; outputs are never overwritten")
    rd = b["boundaries"].get("run_dir")
    if rd:
        pref = [str(root / p) if not os.path.isabs(p) else p for p in b["boundaries"]["write_prefixes"]]
        if not any(str(pathlib.Path(rd).resolve()).startswith(str(pathlib.Path(p).resolve()).rstrip("/") + "/") for p in pref):
            problems.append(f"run_dir {rd} is outside the declared write_prefixes")
    for i in b["inputs"]:
        if i.get("missing"):
            problems.append(f"input {i.get('path')} does not exist")
    res = b["resources"]
    free_gib = shutil.disk_usage(root).free / 2 ** 30
    if res.get("nvme_gib") and free_gib < res["nvme_gib"]:
        problems.append(f"free disk {free_gib:.0f} GiB < budget nvme_gib {res['nvme_gib']}")
    host_gib = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2 ** 30
    if res.get("host_memory_gib") and host_gib < res["host_memory_gib"]:
        problems.append(f"host memory {host_gib:.0f} GiB < budget host_memory_gib {res['host_memory_gib']}")
    if problems:
        raise PlanError(problems)
    return {"free_disk_gib": round(free_gib, 1), "host_memory_gib": round(host_gib, 1), "commands": len(b["commands"])}


def _parse_measurements(text: str) -> list[dict]:
    out = []
    for line in text.splitlines():
        if line.startswith(MEASURE_PREFIX):
            try:
                out.append(json.loads(line[len(MEASURE_PREFIX):]))
            except json.JSONDecodeError:
                out.append({"unparsed": line[len(MEASURE_PREFIX):][:200]})
    return out


def _run_commands(cmds, run_dir: pathlib.Path, *, gpu: bool, tag: str) -> tuple[list[dict], bool]:
    results, ok = [], True
    for c in cmds:
        if c.get("hermetic"):   # exactly the frozen environment: nothing is inherited from the invoking shell or unit
            env = dict(c.get("env", {}))
        else:
            env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG", "LC_ALL", "TMPDIR", "NIX_PATH")}
            env.update(c.get("env", {}))
        if not gpu:
            env["CUDA_VISIBLE_DEVICES"] = ""
            env["NVIDIA_VISIBLE_DEVICES"] = "void"
        log = run_dir / f"{tag}-{c['id']}.log"
        t0 = time.time()
        with open(log, "wb") as lf:
            try:
                p = subprocess.run(c["argv"], cwd=c.get("cwd") or None, env=env, stdout=lf, stderr=subprocess.STDOUT, timeout=c.get("timeout_s", 3600))
                rc = p.returncode
            except subprocess.TimeoutExpired:
                rc = -9
            except OSError as e:
                lf.write(f"\nexec failed: {e}\n".encode())
                rc = 127
        text = log.read_text(errors="replace")
        rec = {"id": c["id"], "returncode": rc, "duration_s": round(time.time() - t0, 2), "log": str(log), "log_sha256": _sha256_file(log),
               "measurements": _parse_measurements(text)}
        results.append(rec)
        if rc != 0:
            ok = False
            break
    return results, ok


def _finish(plan: FrozenPlan, run_dir: pathlib.Path, ledger_path, started: float, results, ok: bool, rollback_results, backend: str) -> dict:
    artifacts = {}
    for c in plan.body["commands"]:
        for out in c["outputs"]:
            p = pathlib.Path(out)
            artifacts[out] = identity(p if p.is_absolute() else ROOT / p)
    outcome = "completed" if ok else "failed"
    rec = {"experiment_id": plan.experiment_id, "backend": backend, "plan_sha256": plan.plan_sha256, "outcome": outcome,
           "commands": results, "rollback": rollback_results, "artifacts": artifacts, "duration_s": round(time.time() - started, 2),
           "measurements": [m for r in results for m in r["measurements"]], "acceptance_criteria": plan.body["acceptance"],
           "acceptance_evaluated": False}
    (run_dir / "result.json").write_text(json.dumps(rec, indent=2, sort_keys=True, default=str) + "\n")
    ledger.append_run(" && ".join(" ".join(c["argv"]) for c in plan.body["commands"]), {"plan_sha256": plan.plan_sha256, "inputs": plan.body["inputs"]},
                      {"python": plan.body["python"], "locks": plan.body["dependency_locks"]}, artifacts, rec["duration_s"], outcome, ledger_path=ledger_path)
    return rec


def _check_bookkeeping(plan: FrozenPlan, run_dir, ledger_path) -> None:
    """A plan that declares its bookkeeping paths runs only with exactly those: the executor's run directory and the ledger
    are part of the frozen write boundary, not defaults chosen at run time."""
    b = plan.body["boundaries"]
    problems = []
    if b.get("run_dir") and pathlib.Path(run_dir).resolve() != pathlib.Path(b["run_dir"]).resolve():
        problems.append(f"run_dir {run_dir} is not the declared {b['run_dir']}")
    if b.get("ledger") and pathlib.Path(ledger_path).resolve() != pathlib.Path(b["ledger"]).resolve():
        problems.append(f"ledger {ledger_path} is not the declared {b['ledger']}")
    if b.get("run_dir") and pathlib.Path(b["run_dir"]).exists():
        problems.append(f"run_dir {b['run_dir']} already exists; a run directory is never reused")
    if problems:
        raise PlanError(problems)


def _begin(plan: FrozenPlan, run_dir) -> pathlib.Path:
    d = ledger.guard_write_path(run_dir)
    d.mkdir(parents=True, exist_ok=True)
    (d / "plan.json").write_text(plan.to_json() + "\n")
    return d


def execute_cpu(spec: Mapping[str, Any], *, run_dir, ledger_path=ledger.DEFAULT_LEDGER_PATH, root: pathlib.Path = ROOT) -> dict:
    """Run a CPU plan. Needs no GPU authorization and hides every GPU from its commands."""
    if spec.get("backend", "gpu") != "cpu":
        raise PlanError(["execute_cpu runs only specs with backend: cpu"])
    plan = freeze(spec, root=root)
    preflight(plan, root=root)
    d = _begin(plan, run_dir)
    t0 = time.time()
    results, ok = _run_commands(plan.body["commands"], d, gpu=False, tag="run")
    rb = []
    if not ok and plan.body["rollback_commands"]:
        rb, _ = _run_commands(plan.body["rollback_commands"], d, gpu=False, tag="rollback")
    return _finish(plan, d, ledger_path, t0, results, ok, rb, "cpu")


def execute_gpu(spec: Mapping[str, Any], *, run_dir, ledger_path=ledger.DEFAULT_LEDGER_PATH, root: pathlib.Path = ROOT) -> dict:
    """Run a GPU plan. The first thing that can have an effect is the authorization check; a missing, consumed, or
    mismatched authorization raises before any subprocess starts or any file is written."""
    # One freeze, at execution time: every input is hashed now, so the hash compared with the authorization is the state that
    # runs. (A second freeze would only re-hash the 44 GB pack inside the outage window.)
    again = freeze(spec, root=root)
    if again.backend != "gpu":
        raise PlanError(["execute_gpu runs only specs with backend: gpu"])
    _check_bookkeeping(again, run_dir, ledger_path)   # the declared run directory and ledger, before anything is read or written
    try:
        ledger.require_scoped_authorization(again.authorization_step, again.experiment_id, again.plan_sha256, ledger_path)
    except ledger.AuthorizationRequiredError as e:
        if "differs" in str(e):
            raise PlanDriftError(f"{again.experiment_id}: the plan at execution differs from the one authorized; re-freeze and re-authorize") from e
        raise
    preflight(again, root=root)
    d = _begin(again, run_dir)
    # atomic: locked re-read, check and append; a concurrent executor for the same authorization fails here
    ledger.consume_scoped_authorization(again.authorization_step, again.experiment_id, again.plan_sha256, ledger_path)
    t0 = time.time()
    results, ok = _run_commands(again.body["commands"], d, gpu=True, tag="run")
    rb = []
    if not ok and again.body["rollback_commands"]:
        rb, _ = _run_commands(again.body["rollback_commands"], d, gpu=True, tag="rollback")
    return _finish(again, d, ledger_path, t0, results, ok, rb, "gpu")


class NoFrozenCommandsError(RuntimeError):
    """The spec has no `commands`, so there is nothing to freeze or execute."""
