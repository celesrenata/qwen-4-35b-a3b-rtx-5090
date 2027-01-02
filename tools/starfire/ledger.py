"""JSON precision ledger writer (CPU only, stdlib only).

The ledger is `results/starfire/precision/*.json`: small JSON, no logs. It records

  * every fixture's sha256 (from `tools/starfire/fixtures.py`), and
  * the exact command receipt for every run that produced a number in it.

Design rules, taken from `tools/quantize/ledger.py` (the house append-only ledger) and adapted to JSON:

  * append-only: entries are added, never rewritten; the file is read, extended and written back under an exclusive lock.
  * locked: `fcntl.flock(LOCK_EX)` around the read-modify-write, so two concurrent runs cannot interleave.
  * guarded: the writer refuses any path outside the repository's `results/` tree, so a harness run cannot write into
    `deploy/`, `pins/` or `docs/release/`.
  * receipt-shaped: every entry carries the command string, its exit status, the working directory and the UTC timestamp.

Nothing in this module measures anything; it only records what other modules measured.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import platform
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DIR = REPO_ROOT / "results" / "starfire" / "precision"
SCHEMA = "starfire-precision-ledger-1"

# The only directory tree this writer may touch. Anything else is refused.
ALLOWED_ROOTS = (REPO_ROOT / "results",)


class LedgerPathError(PermissionError):
    """Raised when a ledger write is asked for outside the allowed tree."""


def numpy_version() -> str:
    """The numpy version that produced the numbers, or a marker when numpy is not importable.

    The ledger is a record of *which* arithmetic produced a figure, so the numpy build belongs in it. It is recorded as
    a plain string: the writer must stay importable on a machine where numpy is absent, and a reader must never have
    to branch on a type.
    """
    try:
        import numpy as _np
    except Exception:  # pragma: no cover - exercised only off the nix-shell path
        return "numpy-unavailable"
    return str(_np.__version__)


def sha256_file(path: str | Path) -> str | None:
    """sha256 of a file's bytes, as hex. Returns None for a path that is not there."""
    p = Path(path)
    if not p.exists():
        return None
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def pytest_available() -> bool:
    """Whether pytest can be imported in this interpreter.

    The harness is importable without pytest: `tools/starfire/run.py` must work under a numpy-only nix-shell, where
    the battery still runs but the test suite cannot. Callers use this to say so in the receipt instead of failing.
    """
    try:
        import pytest  # noqa: F401
    except Exception:
        return False
    return True


def run_command_receipt(command: list[str], cwd: str | Path | None = None) -> dict:
    """Run `command` and describe what happened, without letting a non-zero exit raise.

    Used by `command_line` in `tools/starfire/run.py` so the recorded receipt is the command that actually ran and its
    real exit status, not a claim about it.
    """
    c = str(cwd) if cwd is not None else str(REPO_ROOT)
    started = datetime.now(timezone.utc)
    try:
        proc = subprocess.run(command, cwd=c, capture_output=True, text=True, check=False)
        rc, out, err = proc.returncode, proc.stdout or "", proc.stderr or ""
    except Exception as exc:  # the command could not even be spawned
        rc, out, err = -1, "", f"{type(exc).__name__}: {exc}"
    return command_receipt(
        subprocess.list2cmdline(command),
        cwd=c,
        exit_code=rc,
        duration_s=(datetime.now(timezone.utc) - started).total_seconds(),
        stdout_sha256=hashlib.sha256(out.encode("utf-8")).hexdigest(),
        stderr_sha256=hashlib.sha256(err.encode("utf-8")).hexdigest(),
    )


def guard_path(path: str | Path) -> Path:
    """Return the resolved path or raise LedgerPathError if it is not under `results/`."""
    p = Path(path).expanduser()
    resolved = (p if p.is_absolute() else REPO_ROOT / p).resolve()
    for root in ALLOWED_ROOTS:
        if resolved == root or root in resolved.parents:
            return resolved
    raise LedgerPathError(f"refusing to write outside the ledger tree: {p} (allowed: {[str(r) for r in ALLOWED_ROOTS]})")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def environment() -> dict:
    """The environment block every entry carries: what ran it, on what, with which interpreter.

    `cpu_only` / `gpu_used` are the load-bearing fields: nothing in `tools/starfire/` opens a device handle, so no
    figure in this repository can have come from a GPU. `numpy` pins the arithmetic version so a later rerun can be
    compared against the same build rather than against whatever happens to be installed.
    """
    return {
        "cpu_only": True,
        "gpu_used": False,
        "python": sys.version.split()[0],
        "numpy": numpy_version(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "pid": os.getpid(),
        "run_id": uuid.uuid4().hex[:12],
    }


def command_receipt(command: str, *, cwd: str | None = None, exit_code: int | None = None,
                    duration_s: float | None = None, stdout_sha256: str | None = None,
                    stderr_sha256: str | None = None) -> dict:
    """The exact command that produced a number, with its observable outcome.

    `stdout_sha256` / `stderr_sha256` let a run be tied to its output without storing the output: the ledger stays small
    and the output stays where it was written.
    """
    return {
        "command": command,
        "cwd": str(cwd) if cwd else str(REPO_ROOT),
        "exit_code": exit_code,
        "duration_s": duration_s,
        "stdout_sha256": stdout_sha256,
        "stderr_sha256": stderr_sha256,
        "timestamp": _now(),
    }


def _load(path: Path) -> dict:
    """Read the ledger, treating a missing *or empty* file as a fresh one.

    The empty case is not hypothetical. `append` opens with mode `a+`, which positions the cursor at end-of-file, and
    `p.parent.mkdir(parents=True)` creates the directory - so on the very first append the path exists but holds zero
    bytes. `json.load` on that raises "Expecting value: line 1 column 1 (char 0)" and the first run of the harness
    would fail while the second one would have worked. An empty file is the same state as no file: an empty ledger.
    """
    if not path.exists():
        return {"schema": SCHEMA, "entries": []}
    with open(path, "r", encoding="utf-8") as fh:
        text = fh.read()
    if not text.strip():
        return {"schema": SCHEMA, "entries": []}
    doc = json.loads(text)
    if doc.get("schema") != SCHEMA:
        raise ValueError(f"{path}: unexpected ledger schema {doc.get('schema')!r}, expected {SCHEMA!r}")
    return doc


def append(path: str | Path, kind: str, payload: Mapping[str, Any], *, command: str = "",
           cwd: str | None = None, exit_code: int | None = None, duration_s: float | None = None,
           stdout_path: str | Path | None = None) -> dict:
    """Append one entry under an exclusive lock. Returns the entry that was written.

    `stdout_path` is the file the command's output went to; its sha256 is recorded so the entry can be tied to that
    output without storing the output itself.
    """
    p = guard_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "timestamp": _now(),
        "kind": kind,
        "env": environment(),
        "receipt": command_receipt(command, cwd=cwd, exit_code=exit_code, duration_s=duration_s,
                                   stdout_sha256=sha256_file(stdout_path) if stdout_path else None),
        "payload": dict(payload),
    }
    with open(p, "a+", encoding="utf-8") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        try:
            fh.seek(0)
            doc = _load(p)
            doc["entries"].append(entry)
            fh.seek(0)
            fh.truncate()
            json.dump(doc, fh, indent=2, sort_keys=True, ensure_ascii=False)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        finally:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    return entry


def read(path: str | Path = DEFAULT_DIR / "ledger.json") -> dict:
    return _load(guard_path(path))


def entries(path: str | Path = DEFAULT_DIR / "ledger.json", kind: str | None = None) -> list[dict]:
    doc = read(path)
    return [e for e in doc["entries"] if kind is None or e["kind"] == kind]


def fixture_index(fixtures: Mapping[str, Any]) -> dict:
    """The fixture block of an entry: name -> sha256, plus the schema and the count."""
    return {"schema": getattr(fixtures, "schema", None) or SCHEMA,
            "n": len(fixtures),
            "sha256": {name: (f.hash if hasattr(f, "hash") else f["hash"]) for name, f in sorted(fixtures.items())}}


def write_fixture_ledger(out_dir: str | Path = DEFAULT_DIR, *, fixtures=None, command: str = "",
                         cwd: str | None = None, exit_code: int = 0, extra: Mapping[str, Any] | None = None) -> dict:
    """Write `fixtures.json` (every fixture hash) and append a `fixtures` entry to `ledger.json`.

    `fixtures.json` is the manifest proper: schema, count, and one sha256 per fixture. The name -> sha256 index is
    kept alongside it in the `index` key so a reader can go from a check result straight to the input hash without
    re-deriving anything.
    """
    from . import fixtures as fx

    out_dir = guard_path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    fx_mod = fx
    fixtures = fixtures if fixtures is not None else fx_mod.build_all()
    manifest = fx_mod.fixture_manifest(fixtures)
    manifest["index"] = fixture_index({name: {"hash": f.hash, "seed": f.seed} for name, f in fixtures.items()})
    (out_dir / "fixtures.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    entry = append(out_dir / "ledger.json", "fixtures", {"manifest": manifest, "extra": dict(extra or {})},
                   command=command, cwd=cwd, exit_code=exit_code, stdout_path=out_dir / "fixtures.json")
    return {"path": str(out_dir / "fixtures.json"), "ledger": str(out_dir / "ledger.json"), "entry": entry,
            "manifest": manifest}


def write_result_ledger(out_dir: str | Path = DEFAULT_DIR, *, name: str, results: Mapping[str, Any],
                        command: str = "", cwd: str | None = None, exit_code: int = 0,
                        duration_s: float | None = None, fixtures=None,
                        stdout_path: str | Path | None = None) -> dict:
    """Append one measured result with its command receipt and the fixture hashes it was computed from."""
    from . import fixtures as fx

    out_dir = guard_path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    fixtures = fixtures if fixtures is not None else fx.build_all()
    payload = {"name": name, "cpu_only": True, "gpu_used": False,
               "results": json.loads(json.dumps(results, default=_json_default))}
    # a per-result JSON file as well, so a single result can be read without parsing the whole ledger
    path = out_dir / f"{name}.json"
    doc = {"schema": SCHEMA, "name": name, "cpu_only": True, "gpu_used": False,
           "fixtures": fixture_index({n: {"hash": f.hash, "seed": f.seed} for n, f in fixtures.items()}),
           "receipt": command_receipt(command, cwd=cwd, exit_code=exit_code, duration_s=duration_s,
                                      stdout_sha256=sha256_file(stdout_path or path)),
           "results": payload["results"]}
    path.write_text(json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    entry = append(out_dir / "ledger.json", "result", payload, command=command, cwd=cwd, exit_code=exit_code,
                   duration_s=duration_s, stdout_path=stdout_path or path)
    return {"path": str(path), "entry": entry}


def _json_default(o):
    import numpy as np

    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, (set, frozenset)):
        return sorted(o)
    if isinstance(o, Path):
        return str(o)
    raise TypeError(f"not JSON serialisable: {type(o).__name__}")
