"""Append-only Execution_Ledger writer and safety guards (Requirements 14, 16.1).

CPU-only, stdlib-only. The ledger is `docs/QUANTIZATION_EXECUTION_LEDGER.md`.
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LEDGER_PATH = REPO_ROOT / "docs" / "QUANTIZATION_EXECUTION_LEDGER.md"
INKLING_REPO_NAME = "inkling-2-mini-rtx-5090"
INKLING_REPO_PATH = REPO_ROOT.parent / INKLING_REPO_NAME

ENTRY_HEADING = "## Entry"
_JSON_BLOCK = re.compile(r"```json\n(.*?)\n```", re.DOTALL)
_RUN_FIELDS = ("command", "inputs", "revisions", "outputs", "duration_s", "outcome")


class AuthorizationRequiredError(RuntimeError):
    """Raised when a step lacks a recorded Authorized_Action."""


class ForbiddenPathError(PermissionError):
    """Raised on an attempt to write into the sibling Inkling repository."""


def _is_inkling(path: Path, inkling_root: Path) -> bool:
    resolved = path.expanduser().resolve()
    root = inkling_root.resolve()
    return resolved == root or root in resolved.parents or INKLING_REPO_NAME in resolved.parts


def guard_write_path(path: str | Path, inkling_root: Path = INKLING_REPO_PATH) -> Path:
    """Return the resolved path, or raise ForbiddenPathError if inside the Inkling repo (14.6)."""
    p = Path(path)
    if _is_inkling(p, inkling_root):
        raise ForbiddenPathError(f"write to sibling Inkling repository refused: {p}")
    return p.expanduser().resolve()


def open_for_write(path: str | Path, mode: str = "w", inkling_root: Path = INKLING_REPO_PATH, **kw: Any):
    """open() wrapper that rejects Inkling paths for any writing mode."""
    if any(c in mode for c in "wax+"):
        guard_write_path(path, inkling_root)
    return open(path, mode, **kw)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _entry_text(entry: Mapping[str, Any]) -> str:
    body = json.dumps(entry, indent=2, sort_keys=True, ensure_ascii=False)
    return f"\n{ENTRY_HEADING} {entry['timestamp']} ({entry['kind']})\n\n```json\n{body}\n```\n"


def _write_locked(fh, text: str) -> None:
    fh.write(text)
    fh.flush()
    os.fsync(fh.fileno())


def _append(ledger_path: Path, entry: Mapping[str, Any]) -> None:
    guard_write_path(ledger_path)
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    # append mode only (never rewrites), under an exclusive lock so concurrent writers cannot interleave or race a consumption
    with open(ledger_path, "a", encoding="utf-8") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        try:
            _write_locked(fh, _entry_text(entry))
        finally:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


def append_run(
    command: str,
    inputs: Sequence[Any] | Mapping[str, Any],
    revisions: Mapping[str, str],
    outputs: Sequence[Any] | Mapping[str, Any],
    duration_s: float,
    outcome: str,
    ledger_path: str | Path = DEFAULT_LEDGER_PATH,
) -> dict[str, Any]:
    """Append one run record (16.1) and return it."""
    entry = {
        "kind": "run",
        "timestamp": _now(),
        "command": command,
        "inputs": inputs,
        "revisions": dict(revisions),
        "outputs": outputs,
        "duration_s": duration_s,
        "outcome": outcome,
    }
    _append(Path(ledger_path), entry)
    return entry


def record_authorization(
    step: str,
    approved_by: str,
    note: str = "",
    ledger_path: str | Path = DEFAULT_LEDGER_PATH,
    *,
    experiment_id: str | None = None,
    plan_sha256: str | None = None,
) -> dict[str, Any]:
    """Append an Authorized_Action for `step`. Only call on explicit user approval.
    With `experiment_id` and `plan_sha256` the authorization is scoped: it covers exactly that frozen plan, once
    (see require_scoped_authorization). Without them it is the legacy step-wide form."""
    if not step or not approved_by:
        raise ValueError("step and approved_by are required")
    if (experiment_id is None) != (plan_sha256 is None):
        raise ValueError("experiment_id and plan_sha256 go together")
    entry = {
        "kind": "authorization",
        "timestamp": _now(),
        "step": step,
        "approved_by": approved_by,
        "note": note,
    }
    if experiment_id is not None:
        entry.update(experiment_id=experiment_id, plan_sha256=plan_sha256, single_use=True, auth_id=uuid.uuid4().hex)
    _append(Path(ledger_path), entry)
    return entry


def read_entries(ledger_path: str | Path = DEFAULT_LEDGER_PATH) -> list[dict[str, Any]]:
    path = Path(ledger_path)
    if not path.exists():
        return []
    return [json.loads(m) for m in _JSON_BLOCK.findall(path.read_text(encoding="utf-8"))]


def require_authorization(step: str, ledger_path: str | Path = DEFAULT_LEDGER_PATH) -> dict[str, Any]:
    """Raise AuthorizationRequiredError unless an Authorized_Action for `step` is recorded.

    Call this first in any GPU/cloud/publish entry point, before allocating resources
    (14.3, 14.5). Returns the matching authorization entry.
    """
    for entry in reversed(read_entries(ledger_path)):
        if entry.get("kind") == "authorization" and entry.get("step") == step:
            return entry
    raise AuthorizationRequiredError(
        f"no Authorized_Action recorded in the Execution_Ledger for step {step!r}"
    )


def require_scoped_authorization(step: str, experiment_id: str, plan_sha256: str,
                                 ledger_path: str | Path = DEFAULT_LEDGER_PATH) -> dict[str, Any]:
    """Return the unconsumed single-use authorization for exactly this step, experiment and frozen plan hash.
    Authorizing experiment A never covers experiment B, a changed plan of A, or a second run of A.
    Step-wide (unscoped) authorizations do not satisfy this check. Read-only; use consume_scoped_authorization to use one."""
    return _find_scoped(read_entries(ledger_path), step, experiment_id, plan_sha256)


def consume_scoped_authorization(step: str, experiment_id: str, plan_sha256: str,
                                 ledger_path: str | Path = DEFAULT_LEDGER_PATH) -> dict[str, Any]:
    """Find and consume the authorization for exactly this plan in one critical section: the ledger is locked exclusively,
    re-read, checked, and the consumption is appended and fsynced before the lock is released. Two executors racing for one
    authorization cannot both succeed; the loser raises AuthorizationRequiredError. Returns the authorization entry."""
    path = Path(ledger_path)
    guard_write_path(path)
    with open(path, "a+", encoding="utf-8") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        try:
            fh.seek(0)
            entries = [json.loads(m) for m in _JSON_BLOCK.findall(fh.read())]
            entry = _find_scoped(entries, step, experiment_id, plan_sha256)
            rec = _consumption(entry)
            fh.seek(0, os.SEEK_END)
            _write_locked(fh, _entry_text(rec))
        finally:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    return entry


def _consumption(entry: Mapping[str, Any]) -> dict[str, Any]:
    return {"kind": "consumption", "timestamp": _now(), "authorization_timestamp": entry["timestamp"], "authorization_id": entry.get("auth_id"),
            "step": entry["step"], "experiment_id": entry["experiment_id"], "plan_sha256": entry["plan_sha256"]}


def _find_scoped(entries: list[dict[str, Any]], step: str, experiment_id: str, plan_sha256: str) -> dict[str, Any]:
    consumed = {e.get("authorization_id") or (e.get("authorization_timestamp"), e.get("plan_sha256")) for e in entries if e.get("kind") == "consumption"}
    saw_other_plan = False
    for entry in reversed(entries):
        if entry.get("kind") != "authorization" or entry.get("step") != step or entry.get("experiment_id") != experiment_id:
            continue
        if entry.get("plan_sha256") != plan_sha256:
            saw_other_plan = True
            continue
        if (entry.get("auth_id") or (entry["timestamp"], plan_sha256)) in consumed:
            continue
        return entry
    why = "the frozen plan differs from the one authorized" if saw_other_plan else "no unconsumed authorization for this experiment"
    raise AuthorizationRequiredError(f"step {step!r}, experiment {experiment_id!r}: {why}")


def consume_authorization(entry: Mapping[str, Any], ledger_path: str | Path = DEFAULT_LEDGER_PATH) -> dict[str, Any]:
    """Mark a scoped authorization as used. Call after verification and before the first side effect."""
    rec = _consumption(entry)
    _append(Path(ledger_path), rec)
    return rec
