"""Export_Bundle writer and integrity verifier (Requirements 6.4, 8.8, 13.1-13.6). CPU-only.

`export_bundle()` writes a safetensors file, a Basalt pack (stubbed with a `pending` marker unless a real
pack is supplied), the manifest, a tensor inventory, SHA-256 checksums, tokenizer/config copies, the MTP
report and a `bundle.json` index. It then reloads the bundle and compares every tensor name, shape and
dtype to the inventory and manifest. Any integrity failure marks the bundle `invalid` and withholds
promotion. GPU-dependent reports (activation quantization, dispatch, Basalt layout) are `pending`.

The safetensors container is written and read here with the stdlib and numpy, so no extra dependency is
needed; the on-disk format is the standard one (8-byte LE header length, JSON header, raw data).
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import shutil
import struct
import subprocess
import sys
from typing import Any, Mapping, Sequence

import numpy as np

_TOOLS = pathlib.Path(__file__).resolve().parent.parent
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))
import foxfire_env  # noqa: E402,F401
from foxfire_quantize import ledger  # noqa: E402
from foxfire_quantize.manifest import PrecisionManifest, group_of  # noqa: E402

SAFETENSORS_NAME = "model.safetensors"
BASALT_NAME = "model.basalt"
BASALT_PENDING_NAME = "basalt_pack.pending.json"
CHECKSUMS_NAME = "checksums.json"
BUNDLE_NAME = "bundle.json"
INVENTORY_NAME = "inventory.json"
MANIFEST_NAME = "manifest.json"
MTP_NAME = "mtp_report.json"

VALID, INVALID = "valid", "invalid"
PASSED, FAILED, PENDING = "passed", "failed", "pending"

_DTYPE_TO_ST = {
    "float64": "F64", "float32": "F32", "float16": "F16", "int64": "I64", "int32": "I32",
    "int16": "I16", "int8": "I8", "uint8": "U8", "uint16": "U16", "uint32": "U32", "bool": "BOOL",
}
_ST_TO_DTYPE = {v: k for k, v in _DTYPE_TO_ST.items()}

# Reports that need a GPU or the real Basalt converter (13.4 "pending").
GPU_DEPENDENT_REPORTS = ("basalt_layout", "activation_quantization", "dispatch")


class ExportIntegrityError(RuntimeError):
    """Raised by `export_bundle(..., raise_on_invalid=True)` when the bundle is invalid."""


# ----------------------------------------------------------------------------- safetensors
def write_safetensors(path: str | pathlib.Path, tensors: Mapping[str, np.ndarray]) -> None:
    header: dict[str, Any] = {}
    chunks: list[bytes] = []
    offset = 0
    for name in sorted(tensors):
        arr = np.asarray(tensors[name], order="C")
        dt = _DTYPE_TO_ST.get(arr.dtype.name)
        if dt is None:
            raise ValueError(f"tensor {name!r}: dtype {arr.dtype} is not exportable")
        raw = arr.astype(arr.dtype.newbyteorder("<"), copy=False).tobytes()
        header[name] = {"dtype": dt, "shape": list(arr.shape), "data_offsets": [offset, offset + len(raw)]}
        chunks.append(raw)
        offset += len(raw)
    hdr = json.dumps(header, separators=(",", ":"), sort_keys=True).encode()
    hdr += b" " * (-len(hdr) % 8)
    p = ledger.guard_write_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "wb") as f:
        f.write(struct.pack("<Q", len(hdr)))
        f.write(hdr)
        for c in chunks:
            f.write(c)


def read_safetensors_header(path: str | pathlib.Path) -> dict[str, dict[str, Any]]:
    with open(path, "rb") as f:
        (n,) = struct.unpack("<Q", f.read(8))
        header = json.loads(f.read(n))
    header.pop("__metadata__", None)
    return header


def read_safetensors(path: str | pathlib.Path) -> dict[str, np.ndarray]:
    path = pathlib.Path(path)
    header = read_safetensors_header(path)
    with open(path, "rb") as f:
        (n,) = struct.unpack("<Q", f.read(8))
        base = 8 + n
        out = {}
        for name, h in header.items():
            a, b = h["data_offsets"]
            f.seek(base + a)
            dtype = np.dtype(_ST_TO_DTYPE[h["dtype"]]).newbyteorder("<")
            out[name] = np.frombuffer(f.read(b - a), dtype=dtype).reshape(h["shape"]).copy()
    return out


# ----------------------------------------------------------------------------- helpers
def sha256_file(path: str | pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def tensor_inventory(tensors: Mapping[str, np.ndarray]) -> dict[str, dict[str, Any]]:
    return {n: {"shape": list(a.shape), "dtype": _DTYPE_TO_ST[a.dtype.name]} for n, a in sorted(tensors.items())}


def _write_json(path: pathlib.Path, obj: Any) -> None:
    p = ledger.guard_write_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, sort_keys=True, indent=2) + "\n")


def _check_names_shapes_dtypes(
    expected: Mapping[str, Mapping[str, Any]], actual: Mapping[str, Mapping[str, Any]]
) -> list[str]:
    out: list[str] = []
    for n in sorted(set(expected) - set(actual)):
        out.append(f"missing tensor {n!r}")
    for n in sorted(set(actual) - set(expected)):
        out.append(f"unexpected tensor {n!r}")
    for n in sorted(set(expected) & set(actual)):
        e, a = expected[n], actual[n]
        if list(e["shape"]) != list(a["shape"]):
            out.append(f"{n!r}: shape {list(a['shape'])} != expected {list(e['shape'])}")
        if e["dtype"] != a["dtype"]:
            out.append(f"{n!r}: dtype {a['dtype']} != expected {e['dtype']}")
    return out


def check_fp4_scale_hierarchy(tensors: Mapping[str, np.ndarray]) -> list[str]:
    """FP4 encoding and scale hierarchy for every `X`/`X_scale`/`X_scale_2` triple (CPU-checkable part).

    Codes are uint8 (two E2M1 nibbles per byte); `X_scale` is a per-16 block scale over the unpacked last
    axis; `X_scale_2` is a scalar FP32 tensor scale.
    """
    out: list[str] = []
    for name in sorted(tensors):
        if not name.endswith("_scale"):
            continue
        base = name[: -len("_scale")]
        codes, scale = tensors.get(base), tensors[name]
        if codes is None:
            continue
        if codes.dtype != np.uint8:
            out.append(f"{base!r}: FP4 codes must be uint8, got {codes.dtype}")
            continue
        if scale.dtype.kind != "f":
            out.append(f"{name!r}: block scale must be floating point, got {scale.dtype}")
        want = codes.shape[:-1] + (codes.shape[-1] * 2 // 16,)
        if codes.shape[-1] * 2 % 16 or tuple(scale.shape) != want:
            out.append(f"{name!r}: shape {tuple(scale.shape)} inconsistent with codes {codes.shape} (expected {want})")
        s2 = tensors.get(base + "_scale_2")
        if s2 is None:
            out.append(f"{base!r}: missing second-level scale {base + '_scale_2'!r}")
        elif s2.dtype != np.float32 or s2.size != 1:
            out.append(f"{base + '_scale_2'!r}: must be a single FP32 value, got {s2.dtype} {s2.shape}")
        elif not np.isfinite(s2).all() or float(s2.reshape(-1)[0]) <= 0:
            out.append(f"{base + '_scale_2'!r}: must be finite and positive")
    return out


def verify_basalt_pack(pack_path: str | pathlib.Path | None) -> dict[str, Any]:
    """Run tools/recon/pack_inventory.py on a real Basalt pack. `pending` when no pack exists."""
    if pack_path is None or not pathlib.Path(pack_path).exists():
        return {"status": PENDING, "reason": "Basalt pack not produced (real converter needs GPU/heavy tooling)"}
    script = _TOOLS / "recon" / "pack_inventory.py"
    r = subprocess.run([sys.executable, str(script), str(pack_path)], capture_output=True, text=True)
    if r.returncode != 0:
        return {"status": FAILED, "detail": r.stderr.strip()[-2000:]}
    return {"status": PASSED, "inventory_sha256": hashlib.sha256(r.stdout.encode()).hexdigest()}


# ----------------------------------------------------------------------------- verification
def verify_bundle(bundle_dir: str | pathlib.Path, update: bool = True) -> dict[str, Any]:
    """Re-verify an exported bundle from disk: checksums, then reload vs inventory and manifest.

    With `update`, `bundle.json` is rewritten with the new status (`invalid` and promotion withheld on any
    failure). Returns the updated bundle record.
    """
    d = pathlib.Path(bundle_dir)
    bundle = json.loads((d / BUNDLE_NAME).read_text())
    failures: list[str] = []

    checksums = json.loads((d / CHECKSUMS_NAME).read_text())
    for rel, want in sorted(checksums.items()):
        p = d / rel
        if not p.exists():
            failures.append(f"checksum: {rel} is missing")
        elif sha256_file(p) != want:
            failures.append(f"checksum: {rel} does not match recorded SHA-256")

    inventory = json.loads((d / INVENTORY_NAME).read_text())
    st = d / SAFETENSORS_NAME
    if st.exists():
        try:
            failures += [f"reload: {m}" for m in _check_names_shapes_dtypes(inventory, read_safetensors_header(st))]
            tensors = read_safetensors(st)
            failures += [f"fp4: {m}" for m in check_fp4_scale_hierarchy(tensors)]
            manifest = PrecisionManifest.from_json((d / MANIFEST_NAME).read_text())
            failures += [f"manifest: {m}" for m in manifest.defects()]
            assigned = {g.group for g in manifest.groups}
            for n in sorted(tensors):
                base = re.sub(r"_scale(_2)?$", "", n)
                if group_of(base) not in assigned:
                    failures.append(f"manifest: tensor {n!r} (group {group_of(base)!r}) is not covered by the manifest")
        except Exception as e:  # corrupt container or manifest
            failures.append(f"reload: {type(e).__name__}: {e}")
    else:
        failures.append(f"{SAFETENSORS_NAME} is missing")

    reports = dict(bundle.get("reports", {}))
    reports["integrity"] = {"status": FAILED if failures else PASSED, "failures": failures}
    bundle["reports"] = reports
    bundle["status"] = INVALID if failures else VALID
    pending = sorted(k for k, v in reports.items() if v.get("status") == PENDING)
    bundle["pending_reports"] = pending
    bundle["promotable"] = not failures and not pending  # GPU-dependent reports must be resolved first
    bundle["promotion_withheld_reason"] = None if not failures else "integrity failure: " + failures[0]
    if update:
        _write_json(d / BUNDLE_NAME, bundle)
    return bundle


# ----------------------------------------------------------------------------- export
def export_bundle(
    tensors: Mapping[str, np.ndarray],
    manifest: PrecisionManifest,
    out_dir: str | pathlib.Path,
    *,
    revisions: Mapping[str, str],
    calibration_identity: Mapping[str, Any] | None = None,
    mtp_report: Any = None,
    tokenizer_files: Sequence[str | pathlib.Path] = (),
    config_files: Sequence[str | pathlib.Path] = (),
    basalt_pack: str | pathlib.Path | None = None,
    raise_on_invalid: bool = False,
) -> dict[str, Any]:
    """Write the Export_Bundle under `out_dir` and return the verified bundle record.

    `basalt_pack` is an already converted pack to copy and verify; without it a `pending` marker is
    written instead of running the real converter.
    """
    d = ledger.guard_write_path(out_dir)
    d.mkdir(parents=True, exist_ok=True)
    files: list[str] = []

    write_safetensors(d / SAFETENSORS_NAME, tensors)
    files.append(SAFETENSORS_NAME)
    inventory = tensor_inventory(tensors)
    _write_json(d / INVENTORY_NAME, inventory)
    files.append(INVENTORY_NAME)
    ledger.guard_write_path(d / MANIFEST_NAME).write_text(manifest.to_json() + "\n")
    files.append(MANIFEST_NAME)

    if basalt_pack is not None and pathlib.Path(basalt_pack).exists():
        shutil.copyfile(basalt_pack, ledger.guard_write_path(d / BASALT_NAME))
        files.append(BASALT_NAME)
        basalt_report = verify_basalt_pack(d / BASALT_NAME)
    else:
        basalt_report = verify_basalt_pack(None)
        _write_json(d / BASALT_PENDING_NAME, {"status": PENDING, "reason": basalt_report["reason"]})
        files.append(BASALT_PENDING_NAME)

    if mtp_report is not None:
        _write_json(d / MTP_NAME, json.loads(mtp_report.to_json()) if hasattr(mtp_report, "to_json") else mtp_report)
        files.append(MTP_NAME)

    for group, srcs in (("tokenizer", tokenizer_files), ("config", config_files)):
        for s in srcs:
            rel = f"{group}/{pathlib.Path(s).name}"
            (d / group).mkdir(exist_ok=True)
            shutil.copyfile(s, ledger.guard_write_path(d / rel))
            files.append(rel)

    _write_json(d / CHECKSUMS_NAME, {rel: sha256_file(d / rel) for rel in sorted(files)})

    reports: dict[str, Any] = {
        "basalt_layout": basalt_report,
        "activation_quantization": {"status": PENDING, "reason": "needs GPU activation calibration run"},
        "dispatch": {"status": PENDING, "reason": "needs GPU kernel dispatch run"},
    }
    if basalt_report["status"] == FAILED:
        reports["basalt_layout"] = basalt_report
    _write_json(d / BUNDLE_NAME, {
        "status": VALID, "promotable": False,
        "revisions": dict(revisions),
        "calibration_identity": dict(calibration_identity) if calibration_identity else None,
        "policy": manifest.policy,
        "files": sorted(files),
        "pending_reports": sorted(k for k, v in reports.items() if v["status"] == PENDING),
        "reports": reports,
    })
    bundle = verify_bundle(d)
    if basalt_report["status"] == FAILED and bundle["status"] == VALID:
        bundle["status"], bundle["promotable"] = INVALID, False
        bundle["promotion_withheld_reason"] = "Basalt pack verification failed"
        _write_json(d / BUNDLE_NAME, bundle)
    if bundle["status"] == INVALID and raise_on_invalid:
        raise ExportIntegrityError(bundle["promotion_withheld_reason"])
    return bundle
