"""MTP preservation diff (Requirements 6.1, 6.3, 6.4). CPU-only, header data only.

Compares `mtp.*` tensors (name, shape, dtype) of a candidate against the base checkpoint and
emits an MtpReport. Import as `foxfire_inspect.mtp_diff` after `import foxfire_env`.

Status: `incomplete` if any base MTP tensor is absent from the candidate; else `modified` if any
tensor's dtype or shape differs or the candidate adds MTP tensors; else `complete`.
"""
from __future__ import annotations

import dataclasses
import json
import pathlib
from dataclasses import dataclass, field
from typing import Iterable, Literal

MTP_PREFIX = "mtp."


def is_mtp(name: str) -> bool:
    return name.startswith(MTP_PREFIX) or f".{MTP_PREFIX}" in name


@dataclass(frozen=True)
class MtpReport:
    checkpoint: str
    base_tensor_count: int
    candidate_tensor_count: int
    missing: list[str]
    dtype_changed: list[tuple[str, str, str]]  # name, base_dtype, candidate_dtype
    status: Literal["complete", "incomplete", "modified"]
    # Additions beyond design.md's fields (both default empty); either one yields "modified".
    shape_changed: list[tuple[str, tuple[int, ...], tuple[int, ...]]] = field(default_factory=list)
    added: list[str] = field(default_factory=list)

    def to_json(self) -> str:
        return json.dumps(dataclasses.asdict(self), sort_keys=True)


def _sig(t) -> tuple[tuple[int, ...], str]:
    """Accept TensorRecord-like objects or header dicts ({'shape','dtype'})."""
    if isinstance(t, dict):
        return tuple(t["shape"]), str(t["dtype"])
    return tuple(t.shape), str(t.dtype)


def _mtp_map(tensors: Iterable) -> dict[str, tuple[tuple[int, ...], str]]:
    if isinstance(tensors, dict):
        items = tensors.items()
    else:
        items = ((t.name, t) for t in tensors)
    return {n: _sig(t) for n, t in items if is_mtp(n)}


def diff_mtp(checkpoint: str, base: Iterable | dict, candidate: Iterable | dict) -> MtpReport:
    """`base`/`candidate`: iterable of TensorRecord-like objects, or dict name -> {shape, dtype}."""
    b, c = _mtp_map(base), _mtp_map(candidate)
    missing = sorted(n for n in b if n not in c)
    dtype_changed = [(n, b[n][1], c[n][1]) for n in sorted(b) if n in c and b[n][1] != c[n][1]]
    shape_changed = [(n, b[n][0], c[n][0]) for n in sorted(b) if n in c and b[n][0] != c[n][0]]
    added = sorted(n for n in c if n not in b)
    if missing:
        status = "incomplete"
    elif dtype_changed or shape_changed or added:
        status = "modified"
    else:
        status = "complete"
    return MtpReport(checkpoint, len(b), len(c), missing, dtype_changed, status, shape_changed, added)


def write_jsonl(reports: Iterable[MtpReport], path: str | pathlib.Path) -> None:
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w") as f:
        for r in reports:
            f.write(r.to_json() + "\n")
