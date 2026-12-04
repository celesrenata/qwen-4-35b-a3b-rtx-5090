"""Policy manifests R0..R7 loading and the R0 byte-identical reproduction check (Requirements 9.1-9.4).

R0 passes the RadixArk checkpoint through unchanged. `recon/raw/hdr_radix.json` stores per-tensor
name, dtype, shape and shard (no content hashes), so reproduction is asserted by comparing a SHA-256
over the canonical (name, dtype, shape, shard) table plus the total byte count of the planned or
produced output against the same digest of the header file.
"""
from __future__ import annotations

import collections
import hashlib
import json
import pathlib
from typing import Any, Mapping

from . import manifest as mf
import inventory  # tools/recon (path registered by manifest.py)

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
RECIPES = ROOT / "recipes" / "foxfire"
HDR_RADIX = ROOT / "recon" / "raw" / "hdr_radix.json"
POLICIES = tuple(f"R{i}" for i in range(8))

# source dtype (safetensors) -> manifest format, used to decide whether a declared format is a no-op
_DTYPE_FORMAT = {"BF16": "bf16", "F16": "fp16", "F32": "fp32", "F8_E4M3": "fp8_e4m3", "F8_E5M2": "fp8_e5m2"}


class R0ReproductionError(AssertionError):
    def __init__(self, defects):
        self.defects = list(defects)
        super().__init__("R0 does not reproduce RadixArk:\n" + "\n".join(f"  - {d}" for d in self.defects))


def load_policy(name: str, recipes_dir: str | pathlib.Path = RECIPES) -> mf.PrecisionManifest:
    return mf.PrecisionManifest.load_yaml(pathlib.Path(recipes_dir) / f"{name.lower()}.yaml")


def load_all(recipes_dir: str | pathlib.Path = RECIPES) -> dict[str, mf.PrecisionManifest]:
    return {n: load_policy(n, recipes_dir) for n in POLICIES}


def load_header(path: str | pathlib.Path = HDR_RADIX) -> dict[str, Any]:
    return json.load(open(path))["tensors"]


def header_checksum(tensors: Mapping[str, Mapping[str, Any]]) -> str:
    """SHA-256 of the canonical, name-sorted tensor table."""
    h = hashlib.sha256()
    for n in sorted(tensors):
        v = tensors[n]
        h.update(f"{n}\t{v['dtype']}\t{','.join(map(str, v['shape']))}\t{v.get('shard', '')}\n".encode())
    return h.hexdigest()


def total_bytes(tensors: Mapping[str, Mapping[str, Any]]) -> int:
    return sum(inventory.nbytes(v) for v in tensors.values())


def _dominant_format(tensors: Mapping[str, Mapping[str, Any]], group: str) -> str | None:
    by: collections.Counter = collections.Counter()
    for n, v in tensors.items():
        if mf.group_of(n) == group:
            by[v["dtype"]] += inventory.nbytes(v)
    return _DTYPE_FORMAT.get(by.most_common(1)[0][0]) if by else None


def planned_output(manifest: mf.PrecisionManifest, source: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """Tensor table the manifest would emit if it is a no-op; raises if any group changes encoding."""
    specs = {g.group: g for g in manifest.groups}
    out: dict[str, Any] = {}
    changed: list[str] = []
    for n, v in source.items():
        g = mf.group_of(n)
        spec = specs.get(g)
        if spec is None:
            changed.append(f"{n}: group {g!r} not assigned")
        elif spec.format == "omit":
            changed.append(f"group {g!r} is omitted")
        elif spec.format != "passthrough" and spec.format != _dominant_format(source, g):
            changed.append(f"group {g!r} is re-encoded to {spec.format!r}")
        else:
            out[n] = dict(v)
    if changed:
        raise R0ReproductionError(sorted(set(changed)))
    return out


def verify_r0(manifest: mf.PrecisionManifest, hdr_path: str | pathlib.Path = HDR_RADIX,
              output: Mapping[str, Mapping[str, Any]] | None = None) -> str:
    """Assert R0 reproduces RadixArk tensor-for-tensor; returns the matching SHA-256.

    With `output=None` the planned output of the manifest is checked; pass the tensor table read from a
    produced checkpoint's headers to check real output.
    """
    source = load_header(hdr_path)
    defects: list[str] = []
    if manifest.policy != "R0" or manifest.parent is not None:
        defects.append("policy must be R0 with no parent")
    try:
        manifest.validate(source)
    except mf.ManifestValidationError as e:
        defects.extend(e.defects)
    if defects:
        raise R0ReproductionError(defects)
    produced = dict(output) if output is not None else planned_output(manifest, source)
    missing, extra = sorted(set(source) - set(produced)), sorted(set(produced) - set(source))
    if missing:
        defects.append(f"{len(missing)} tensor(s) missing from output, e.g. {missing[0]}")
    if extra:
        defects.append(f"{len(extra)} unexpected tensor(s) in output, e.g. {extra[0]}")
    want, got = header_checksum(source), header_checksum(produced)
    if want != got:
        defects.append(f"header checksum {got} != RadixArk {want}")
    if total_bytes(source) != total_bytes(produced):
        defects.append(f"byte count {total_bytes(produced)} != RadixArk {total_bytes(source)}")
    if defects:
        raise R0ReproductionError(defects)
    return want
