"""Precision_Manifest schema, validation and (de)serialization (Requirements 9.2, 9.4-9.8, 9.10, 9.11).

CPU-only. Tensor groups reuse `tools/recon/inventory.py::cat()` categories. A manifest maps each tensor
group to a `TensorGroupSpec`; `parent` records the base policy of cumulative policies. JSON is the
canonical form (sorted keys, groups sorted by name) used for the round-trip check; YAML is the
human-editable form under `recipes/foxfire/`.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
from dataclasses import dataclass
from typing import Any, Iterable, Literal, Mapping

_TOOLS = pathlib.Path(__file__).resolve().parent.parent
if str(_TOOLS / "recon") not in sys.path:
    sys.path.append(str(_TOOLS / "recon"))
import inventory  # noqa: E402  (tools/recon)

# Fixed groups produced by inventory.cat(); "other:<pattern>" groups are also accepted.
KNOWN_GROUPS = frozenset({
    "vision", "mtp.routed_experts", "mtp.other", "ple.ngram_table", "ple.projections_conv_norm",
    "routed_experts", "shared_experts", "router", "hyper_connections", "qsa_indexer",
    "qsa_attention", "gdn", "output_head", "token_embedding", "final_norm",
})
OTHER_PREFIX = "other:"

KNOWN_FORMATS = frozenset({
    "passthrough",  # keep the source encoding unchanged (R0)
    "omit",         # drop the group from the output (R1 text-only packing)
    "bf16", "fp16", "fp32", "fp8_e4m3", "fp8_e5m2", "mxfp8", "nvfp4", "mxfp4", "int8", "q6_k", "q8_0",
})
KNOWN_KV_FORMATS = frozenset({"bf16", "fp16", "fp8_e4m3", "fp8_e5m2", "nvfp4", "int8"})
RESIDENCIES = ("gpu", "host")
POLICY_RE = re.compile(r"^R[0-7]$")

# Fixed invariants (9.5-9.7).
BF16_PINNED_GROUPS = ("router", "hyper_connections", "qsa_indexer")  # routers/gating, hyper-connections, indexer
FP8_FORMATS = frozenset({"fp8_e4m3", "fp8_e5m2"})
PLE_GROUP = "ple.ngram_table"
GDN_STATE_DEFAULT = "fp32"


class ManifestValidationError(ValueError):
    """Raised with every defect found in a manifest."""

    def __init__(self, defects: Iterable[str]):
        self.defects = list(defects)
        super().__init__(
            f"{len(self.defects)} manifest defect(s):\n" + "\n".join(f"  - {d}" for d in self.defects)
        )


def group_of(tensor_name: str) -> str:
    """Tensor group of a source tensor (delegates to inventory.cat)."""
    return inventory.cat(tensor_name)


def is_known_group(group: str) -> bool:
    return group in KNOWN_GROUPS or (group.startswith(OTHER_PREFIX) and len(group) > len(OTHER_PREFIX))


@dataclass(frozen=True)
class TensorGroupSpec:
    group: str
    format: str
    block_size: int | None = None
    scale_layout: str | None = None
    residency: Literal["gpu", "host"] = "gpu"
    kv_format: str | None = None  # separate from weight format (9.8)

    def to_dict(self) -> dict[str, Any]:
        return {
            "group": self.group, "format": self.format, "block_size": self.block_size,
            "scale_layout": self.scale_layout, "residency": self.residency, "kv_format": self.kv_format,
        }

    @staticmethod
    def from_dict(d: Mapping[str, Any], group: str | None = None) -> "TensorGroupSpec":
        allowed = {"group", "format", "block_size", "scale_layout", "residency", "kv_format"}
        extra = set(d) - allowed
        if extra:
            raise ManifestValidationError([f"group {group or d.get('group')!r}: unknown field(s) {sorted(extra)}"])
        name = group if group is not None else d.get("group")
        if not isinstance(name, str) or "format" not in d:
            raise ManifestValidationError([f"group spec {dict(d)!r} needs 'group' and 'format'"])
        return TensorGroupSpec(
            group=name, format=str(d["format"]).lower(), block_size=d.get("block_size"),
            scale_layout=d.get("scale_layout"), residency=d.get("residency", "gpu"),
            kv_format=(str(d["kv_format"]).lower() if d.get("kv_format") is not None else None),
        )


@dataclass(frozen=True)
class PrecisionManifest:
    policy: str
    parent: str | None
    groups: tuple[TensorGroupSpec, ...]
    gdn_state_format: str = GDN_STATE_DEFAULT
    gdn_state_qualification_run: str | None = None  # recorded run that approves a non-FP32 GDN state (9.6)

    def __post_init__(self) -> None:
        # Canonical group order so equality and JSON are order-independent.
        object.__setattr__(self, "groups", tuple(sorted(self.groups, key=lambda g: g.group)))

    # -- serialization -------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        return {
            "policy": self.policy, "parent": self.parent,
            "gdn_state_format": self.gdn_state_format,
            "gdn_state_qualification_run": self.gdn_state_qualification_run,
            "groups": [g.to_dict() for g in self.groups],
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), sort_keys=True, indent=2, ensure_ascii=False)

    @staticmethod
    def from_dict(d: Mapping[str, Any]) -> "PrecisionManifest":
        defects: list[str] = []
        if "policy" not in d:
            defects.append("manifest has no 'policy'")
        extra = set(d) - {"policy", "parent", "groups", "gdn_state_format", "gdn_state_qualification_run"}
        if extra:
            defects.append(f"unknown manifest field(s) {sorted(extra)}")
        raw = d.get("groups", [])
        items: list[tuple[str | None, Mapping[str, Any]]]
        if isinstance(raw, Mapping):
            items = [(k, v) for k, v in raw.items()]
        else:
            items = [(None, v) for v in raw]
        specs: list[TensorGroupSpec] = []
        for key, v in items:
            try:
                specs.append(TensorGroupSpec.from_dict(v, key))
            except ManifestValidationError as e:
                defects.extend(e.defects)
        if defects:
            raise ManifestValidationError(defects)
        return PrecisionManifest(
            policy=d["policy"], parent=d.get("parent"), groups=tuple(specs),
            gdn_state_format=str(d.get("gdn_state_format", GDN_STATE_DEFAULT)).lower(),
            gdn_state_qualification_run=d.get("gdn_state_qualification_run"),
        )

    @staticmethod
    def from_json(s: str) -> "PrecisionManifest":
        return PrecisionManifest.from_dict(json.loads(s))

    @staticmethod
    def from_yaml(text: str) -> "PrecisionManifest":
        return PrecisionManifest.from_dict(_load_yaml(text))

    @staticmethod
    def load_yaml(path: str | pathlib.Path) -> "PrecisionManifest":
        return PrecisionManifest.from_yaml(pathlib.Path(path).read_text())

    # -- validation ----------------------------------------------------
    def defects(self, source_tensors: Iterable[str] | Mapping[str, Any] | None = None) -> list[str]:
        out: list[str] = []
        if not POLICY_RE.match(str(self.policy)):
            out.append(f"policy {self.policy!r} is not one of R0..R7")
        if self.parent is not None:
            if not POLICY_RE.match(str(self.parent)):
                out.append(f"parent {self.parent!r} is not one of R0..R7")
            elif self.parent == self.policy:
                out.append(f"policy {self.policy} names itself as parent")

        seen: dict[str, int] = {}
        for g in self.groups:
            seen[g.group] = seen.get(g.group, 0) + 1
        for name, n in sorted(seen.items()):
            if n > 1:
                out.append(f"overlapping assignment: group {name!r} is assigned {n} times")

        for g in self.groups:
            if not is_known_group(g.group):
                out.append(f"unknown tensor group {g.group!r}")
            if g.format not in KNOWN_FORMATS:
                out.append(f"group {g.group!r}: unknown format {g.format!r}")
            if g.residency not in RESIDENCIES:
                out.append(f"group {g.group!r}: residency {g.residency!r} not in {RESIDENCIES}")
            if g.kv_format is not None and g.kv_format not in KNOWN_KV_FORMATS:
                out.append(f"group {g.group!r}: unknown kv_format {g.kv_format!r}")
            if g.block_size is not None and (not isinstance(g.block_size, int) or g.block_size <= 0):
                out.append(f"group {g.group!r}: block_size must be a positive integer")

        by_group = {g.group: g for g in self.groups}
        for name in BF16_PINNED_GROUPS:  # 9.5
            g = by_group.get(name)
            if g is not None and g.format != "bf16":
                out.append(f"invariant 9.5: group {name!r} must be bf16, got {g.format!r}")
        ple = by_group.get(PLE_GROUP)  # 9.7
        if ple is not None:
            if ple.format not in FP8_FORMATS:
                out.append(f"invariant 9.7: group {PLE_GROUP!r} must be FP8, got {ple.format!r}")
            if ple.residency != "host":
                out.append(f"invariant 9.7: group {PLE_GROUP!r} must be host-resident, got {ple.residency!r}")
        if self.gdn_state_format != GDN_STATE_DEFAULT and not self.gdn_state_qualification_run:  # 9.6
            out.append(
                f"invariant 9.6: GDN recurrent state must be fp32 (got {self.gdn_state_format!r}) "
                "unless gdn_state_qualification_run records an approving run"
            )

        if source_tensors is not None:  # 9.4
            names = list(source_tensors)
            assigned = set(seen)
            missing: dict[str, int] = {}
            for n in names:
                gr = group_of(n)
                if gr not in assigned:
                    missing[gr] = missing.get(gr, 0) + 1
            for gr, n in sorted(missing.items()):
                out.append(f"{n} source tensor(s) in group {gr!r} are not assigned to any manifest group")
            present = {group_of(n) for n in names}
            for gr in sorted(assigned - present):
                if is_known_group(gr):
                    out.append(f"group {gr!r} is assigned but has no source tensors")
        return out

    def validate(self, source_tensors: Iterable[str] | Mapping[str, Any] | None = None) -> None:
        """Raise ManifestValidationError listing every defect; return None when valid."""
        found = self.defects(source_tensors)
        if found:
            raise ManifestValidationError(found)

    def diff(self, other: "PrecisionManifest") -> list[str]:
        """Names of groups whose spec differs between self and other (e.g. against R0)."""
        a = {g.group: g for g in self.groups}
        b = {g.group: g for g in other.groups}
        return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))


def _load_yaml(text: str) -> Any:
    import yaml

    class _Loader(yaml.SafeLoader):
        pass

    def _construct(loader: yaml.SafeLoader, node: yaml.MappingNode) -> dict:
        seen: set = set()
        dups: list[str] = []
        for k_node, _ in node.value:
            k = loader.construct_object(k_node, deep=True)
            if k in seen:
                dups.append(str(k))
            seen.add(k)
        if dups:
            raise ManifestValidationError(
                [f"overlapping assignment: duplicate YAML key {k!r} (line {node.start_mark.line + 1})" for k in dups]
            )
        return loader.construct_mapping(node, deep=True)

    _Loader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct)
    data = yaml.load(text, Loader=_Loader)
    if not isinstance(data, Mapping):
        raise ManifestValidationError(["manifest YAML must be a mapping"])
    return data
