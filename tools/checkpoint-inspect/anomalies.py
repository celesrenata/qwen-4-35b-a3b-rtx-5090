"""Anomaly detectors over TensorRecord pairs (Requirements 5.1, 5.2, 5.3, 5.5). Pure, CPU-only.

Import as `foxfire_inspect.anomalies` after `import foxfire_env`.

Detectors:
- silent_expansion: candidate encoding is strictly wider (bits per element) than the source's and no
  documented reason is given for that tensor (Req 5.1).
- duplicate_packed_weight: two records in one pack share a logical source tensor but use different
  encodings; the extra copy's bytes are reported (Req 5.2).
- re_encoding: candidate encoding differs from the source's; byte_delta = candidate - source bytes (Req 5.3).

Quantization scale tensors (`.weight_scale`, `.weight_scale_2`, `.input_scale`) are skipped: build_records
maps them to their parent weight, so they would otherwise look like duplicate encodings.
"""
from __future__ import annotations

import dataclasses
import json
from dataclasses import dataclass
from typing import Iterable, Literal, Mapping

from foxfire_inspect.inspect import SCALE_SUFFIXES, TensorRecord

# Effective bits per element. Block formats include their per-block scale overhead.
_BITS: dict[str, float] = {
    "BOOL": 8, "U8": 8, "I8": 8, "F8_E4M3": 8, "F8_E5M2": 8,
    "I16": 16, "U16": 16, "F16": 16, "BF16": 16,
    "I32": 32, "U32": 32, "F32": 32,
    "I64": 64, "U64": 64, "F64": 64,
    "NVFP4": 4.5, "Q8_0": 8.5, "Q6_K": 6.5625, "Q2_0": 2.25,
}
_BLOCK_FORMATS = {"NVFP4", "Q8_0", "Q6_K", "Q2_0"}


@dataclass(frozen=True)
class AnomalyFlag:
    kind: Literal["silent_expansion", "duplicate_packed_weight", "re_encoding"]
    tensor: str
    source_tensor: str | None
    byte_delta: int
    note: str

    def to_json(self) -> str:
        return json.dumps(dataclasses.asdict(self), sort_keys=True, separators=(",", ":"))

    @staticmethod
    def from_json(s: str) -> "AnomalyFlag":
        return AnomalyFlag(**json.loads(s))


def encoding(r: TensorRecord) -> str:
    """Canonical encoding name: block-quant format when set, else the storage dtype."""
    qf = (r.quant_format or "").upper()
    return qf if qf in _BLOCK_FORMATS else r.dtype.upper()


def bits_per_element(r: TensorRecord) -> float | None:
    return _BITS.get(encoding(r))


def is_scale_tensor(r: TensorRecord) -> bool:
    return r.name.endswith(SCALE_SUFFIXES)


def pair_records(source: Iterable[TensorRecord], candidate: Iterable[TensorRecord]
                 ) -> list[tuple[TensorRecord, TensorRecord]]:
    """Match each candidate tensor to its source by `source_tensor` (falling back to same name)."""
    src = {r.name: r for r in source}
    pairs = []
    for c in candidate:
        if is_scale_tensor(c):
            continue
        s = src.get(c.source_tensor) if c.source_tensor else src.get(c.name)
        if s is not None and not is_scale_tensor(s):
            pairs.append((s, c))
    return pairs


def detect_silent_expansion(pairs: Iterable[tuple[TensorRecord, TensorRecord]],
                            documented: Mapping[str, str] | None = None) -> list[AnomalyFlag]:
    """Flag candidates strictly wider than their source. `documented` maps candidate tensor -> reason."""
    documented = documented or {}
    out = []
    for s, c in pairs:
        sb, cb = bits_per_element(s), bits_per_element(c)
        if sb is None or cb is None or cb <= sb or c.name in documented:
            continue
        out.append(AnomalyFlag(
            "silent_expansion", c.name, s.name, c.storage_bytes - s.storage_bytes,
            f"{encoding(s)} ({sb:g} b/elem) -> {encoding(c)} ({cb:g} b/elem) with no documented reason"))
    return out


def detect_re_encoding(pairs: Iterable[tuple[TensorRecord, TensorRecord]]) -> list[AnomalyFlag]:
    """Flag candidates stored in a different encoding than the source; byte_delta = candidate - source."""
    out = []
    for s, c in pairs:
        if encoding(s) == encoding(c):
            continue
        out.append(AnomalyFlag(
            "re_encoding", c.name, s.name, c.storage_bytes - s.storage_bytes,
            f"re-encoded {encoding(s)} -> {encoding(c)}"))
    return out


def detect_duplicate_packed_weight(records: Iterable[TensorRecord]) -> list[AnomalyFlag]:
    """Flag extra copies of one logical weight held in more than one encoding within a single pack.

    Records are grouped by logical identity (`source_tensor`, else `name`). The primary copy is the record
    whose name equals the identity (else the first by name); every other copy with a different encoding is
    flagged with its own bytes as the extra cost.
    """
    groups: dict[str, list[TensorRecord]] = {}
    for r in records:
        if is_scale_tensor(r):
            continue
        groups.setdefault(r.source_tensor or r.name, []).append(r)
    out = []
    for logical, rs in sorted(groups.items()):
        if len({encoding(r) for r in rs}) < 2:
            continue
        primary = next((r for r in rs if r.name == logical), min(rs, key=lambda r: r.name))
        for r in sorted(rs, key=lambda r: r.name):
            if r is primary or encoding(r) == encoding(primary):
                continue
            out.append(AnomalyFlag(
                "duplicate_packed_weight", r.name, logical, r.storage_bytes,
                f"also stored as {encoding(primary)} in {primary.name}; extra copy is {encoding(r)}"))
    return out


def detect_anomalies(source: Iterable[TensorRecord], candidate: Iterable[TensorRecord],
                     documented: Mapping[str, str] | None = None) -> list[AnomalyFlag]:
    """Run all three detectors: pairwise (source vs candidate) and intra-pack duplicates on the candidate."""
    cand = list(candidate)
    pairs = pair_records(source, cand)
    return (detect_silent_expansion(pairs, documented) + detect_re_encoding(pairs)
            + detect_duplicate_packed_weight(cand))


def write_flags_jsonl(flags: Iterable[AnomalyFlag], path) -> None:
    import pathlib
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("".join(f.to_json() + "\n" for f in flags))
