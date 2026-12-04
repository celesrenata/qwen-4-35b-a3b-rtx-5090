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
import os
import pathlib
import re
import resource
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time
import uuid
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
        return {"status": PENDING, "reason": "no Basalt pack supplied; produce one with convert_to_basalt() (CPU, about one minute)"}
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


# ----------------------------------------------------------------------------- native Basalt conversion
# Runs the pinned upstream converter (tools/convert/convert.py) as a subprocess. CPU only. The converter never
# requantizes the RadixArk routed experts (codes and UE4M3 scales are repacked); `verify_native_artifact` proves it.
CONVERTER_REL = pathlib.Path("tools") / "convert" / "convert.py"
FORBIDDEN_CONVERTER_FLAGS = ("--experts-mxfp8", "--mlp-nvfp4", "--requant-dense-q6k", "--gguf", "--into", "--roll-back")
PACK_SIZE_PER_SOURCE_BYTE = 1.05     # measured 1.017 (44.44 GB pack from 43.70 GiB... shards); margin for vision/compat variants
JOURNAL_SUFFIX = ".export-journal.json"
PARTIAL_TAG = ".partial-"


class ExportPreflightError(RuntimeError):
    """Raised before anything is written when a precondition fails; `.failures` lists every failed check."""
    def __init__(self, failures):
        self.failures = list(failures)
        super().__init__("; ".join(self.failures))


class ConversionError(RuntimeError):
    """The converter ran and failed, was interrupted, or produced an artifact that failed verification."""


def _git(tree, *args):
    r = subprocess.run(["git", "-C", str(tree), *args], capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


def converter_tree_identity(converter_tree, pristine_tree, base_rev, patch_files=()):
    """Prove `converter_tree/tools/convert` equals `base_rev` of `pristine_tree` plus `patch_files`, applied in order.
    Returns {ok, problems, base_rev, patches:[{file, sha256}]}."""
    problems = []
    rc, head = _git(pristine_tree, "rev-parse", "HEAD")
    if rc or head != base_rev:
        problems.append(f"pristine tree HEAD {head!r} != pinned {base_rev}")
    with tempfile.TemporaryDirectory(prefix="foxfire-conv-") as td:
        arc = subprocess.run(f"git -C {pristine_tree} archive {base_rev} tools/convert | tar -x -C {td}", shell=True, capture_output=True, text=True)
        if arc.returncode:
            problems.append(f"git archive failed: {arc.stderr.strip()[-200:]}")
        else:
            for pf in patch_files:
                r = subprocess.run(["patch", "-p1", "-s", "-i", str(pathlib.Path(pf).resolve())], cwd=td, capture_output=True, text=True)
                if r.returncode:
                    problems.append(f"patch {pathlib.Path(pf).name} does not apply: {r.stdout.strip()[-200:]}")
            base = pathlib.Path(td) / "tools" / "convert"
            for f in sorted(base.rglob("*")):
                if f.is_file() and "__pycache__" not in f.parts and f.suffix != ".orig":
                    other = pathlib.Path(converter_tree) / "tools" / "convert" / f.relative_to(base)
                    if not other.exists() or other.read_bytes() != f.read_bytes():
                        problems.append(f"converter tree differs from pinned rev + patches: {f.relative_to(base)}")
    return {"ok": not problems, "problems": problems, "base_rev": base_rev,
            "patches": [{"file": str(pf), "sha256": sha256_file(pf)} for pf in patch_files]}


def _shards(checkpoint_dir):
    idx = pathlib.Path(checkpoint_dir) / "model.safetensors.index.json"
    names = sorted(set(json.loads(idx.read_text())["weight_map"].values())) if idx.exists() else \
        sorted(p.name for p in pathlib.Path(checkpoint_dir).glob("*.safetensors"))
    return names


def preflight(checkpoint_dir, out_pack, *, converter_tree, pristine_tree=None, base_rev=None, patch_files=(),
              manifest=None, hash_sources=False, min_free_ratio=1.1, min_host_gib=8.0, argv_extra=()):
    """All checks that must pass before conversion starts. Returns a record; raises ExportPreflightError on failure."""
    failures, rec = [], {}
    ck, out = pathlib.Path(checkpoint_dir), ledger.guard_write_path(out_pack)
    conv = pathlib.Path(converter_tree) / CONVERTER_REL
    if not conv.is_file():
        failures.append(f"converter {conv} not found")
    bad = [f for f in argv_extra if f.split("=")[0] in FORBIDDEN_CONVERTER_FLAGS]
    if bad:
        failures.append(f"converter flags that would requantize or alter calibrated experts are forbidden: {bad}")
    if not (ck / "config.json").is_file():
        failures.append(f"{ck}/config.json missing")
    shard_sizes = {}
    try:
        for n in _shards(ck):
            f = ck / n
            if f.is_file():
                shard_sizes[n] = f.stat().st_size
            else:
                failures.append(f"shard {n} missing")
    except (OSError, ValueError, KeyError) as e:
        failures.append(f"checkpoint index unreadable: {e}")
    rec["source_bytes"] = sum(shard_sizes.values())
    if manifest:
        man = {}
        try:
            for line in pathlib.Path(manifest).read_text().splitlines():
                ident, size, rel = line.split(" ", 2)
                man[rel] = (ident, int(size))
        except (OSError, ValueError) as e:
            failures.append(f"manifest unreadable: {e}")
        for n, size in shard_sizes.items():
            ident, msize = man.get(n, (None, None))
            if ident is None:
                failures.append(f"{n}: not in manifest")
            elif msize != size:
                failures.append(f"{n}: size {size} != manifest {msize}")
            elif hash_sources and ident.startswith("sha256:") and sha256_file(ck / n) != ident.split(":")[1]:
                failures.append(f"{n}: SHA-256 differs from manifest")
        rec["sources_hash_verified"] = bool(hash_sources)
    if out.exists():
        failures.append(f"output {out} already exists; the adapter never overwrites an artifact")
    if not out.parent.is_dir():
        failures.append(f"output directory {out.parent} does not exist")
    else:
        free = shutil.disk_usage(out.parent).free
        need = int(rec["source_bytes"] * PACK_SIZE_PER_SOURCE_BYTE * min_free_ratio)
        rec["disk"] = {"free": free, "required": need}
        if free < need:
            failures.append(f"free space {free} B < required {need} B")
        if not os.access(out.parent, os.W_OK):
            failures.append(f"{out.parent} is not writable")
    host = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
    rec["host_memory_gib"] = round(host, 1)
    if host < min_host_gib:
        failures.append(f"host memory {host:.1f} GiB < {min_host_gib} GiB")
    try:
        import numpy  # noqa: F401
    except ImportError:
        failures.append("numpy is required by the converter")
    if pristine_tree and base_rev:
        ident = converter_tree_identity(converter_tree, pristine_tree, base_rev, patch_files)
        rec["converter_identity"] = ident
        failures += ident["problems"]
    else:
        rec["converter_identity"] = {"ok": None, "note": "no pristine tree / base_rev given: converter provenance unverified"}
    if failures:
        raise ExportPreflightError(failures)
    return rec


def _pid_alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def recover_interrupted(out_pack):
    """Clean the leftovers of an interrupted conversion of `out_pack`. Only files named by this adapter's journal
    (the partial output) are removed; a finished artifact is never touched. Raises if the previous run is alive."""
    out = pathlib.Path(out_pack)
    jp = out.with_name(out.name + JOURNAL_SUFFIX)
    if not jp.exists():
        return None
    j = json.loads(jp.read_text())
    if j.get("state") == "running" and _pid_alive(j["owner_pid"]):
        raise ExportPreflightError([f"another export of {out.name} is running (pid {j['owner_pid']})"])
    removed = []
    part = pathlib.Path(j["partial"])
    if part.exists() and PARTIAL_TAG in part.name and part.parent == out.parent:
        part.unlink()
        removed.append(str(part))
    j.update(state="recovered", removed=removed, recovered_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    archive = jp.with_name(jp.name + f".recovered-{j['run_id']}")
    os.replace(jp, archive)
    archive.write_text(json.dumps(j, indent=2, sort_keys=True) + "\n")
    return j


def _write_json_atomic(path, obj):
    path = pathlib.Path(path)
    tmp = path.with_name(path.name + f".tmp-{os.getpid()}")
    with open(tmp, "w") as f:
        f.write(json.dumps(obj, indent=2, sort_keys=True, default=str) + "\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def verify_native_artifact(pack, *, tools_dir, source_dir=None, deep=True, experts=True, ple_rows=2000,
                           out_json=None, inspector=None):
    """Run recon/inspect_pack.py (pinned Basalt ModelFile reader) and return its record. Every check must pass; a
    failed `routed_experts_preserved_bit_exact` means calibrated experts were altered (e.g. RTN-requantized)."""
    out_json = pathlib.Path(out_json or tempfile.mkstemp(suffix=".json")[1])
    argv = [sys.executable, str(inspector or _TOOLS / "recon" / "inspect_pack.py"), str(pack), "--tools", str(tools_dir), "--out-json", str(out_json)]
    if source_dir:
        argv += ["--source", str(source_dir), "--ple-rows", str(ple_rows)]
        if experts:
            argv += ["--experts"]
    if deep:
        argv += ["--deep"]
    r = subprocess.run(argv, capture_output=True, text=True)
    rec = json.loads(out_json.read_text()) if out_json.exists() and out_json.stat().st_size else {"checks": {}}
    failed = sorted(k for k, v in rec.get("checks", {}).items() if v.get("status") == "failed")
    return {"returncode": r.returncode, "failed_checks": failed, "checks": {k: v["status"] for k, v in rec.get("checks", {}).items()},
            "report": str(out_json), "stderr_tail": r.stderr.strip()[-500:], "ok": r.returncode == 0 and not failed and bool(rec.get("checks"))}


def convert_to_basalt(checkpoint_dir, out_pack, *, converter_tree, tools_dir, name, run_dir,
                      pristine_tree=None, base_rev=None, patch_files=(), manifest=None, hash_sources=False,
                      workers=16, no_vision=True, source_dir_for_verify=None, verify=True, deep_verify=True,
                      timeout_s=None, ledger_path=None, argv_extra=(), _verifier=None):
    """Convert a Model Optimizer NVFP4 Qwen4 checkpoint to a native Basalt pack with the pinned converter.

    Atomicity: the converter writes `<out>.partial-<run>`; the partial is verified, fsynced and hard-linked to the final
    name (link fails if the name exists, so an artifact is never replaced) and the partial is removed. Any failure or
    interruption removes only the partial and leaves a journal. Writes `<out>.provenance.json` and converter logs under
    `run_dir`. Returns the provenance record.
    """
    out = ledger.guard_write_path(out_pack)
    run_dir = ledger.guard_write_path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    recover_interrupted(out)
    pre = preflight(checkpoint_dir, out, converter_tree=converter_tree, pristine_tree=pristine_tree, base_rev=base_rev,
                    patch_files=patch_files, manifest=manifest, hash_sources=hash_sources, argv_extra=argv_extra)
    run_id = uuid.uuid4().hex[:12]
    partial = out.with_name(f"{out.name}{PARTIAL_TAG}{run_id}")
    argv = [sys.executable, str(pathlib.Path(converter_tree) / CONVERTER_REL), "--checkpoint", str(pathlib.Path(checkpoint_dir).resolve()),
            "--out", str(partial), "--name", name, "--workers", str(workers)]
    if no_vision:
        argv.append("--no-vision")
    argv += list(argv_extra)
    log = run_dir / f"convert-{run_id}.log"
    journal = out.with_name(out.name + JOURNAL_SUFFIX)
    _write_json_atomic(journal, {"run_id": run_id, "state": "running", "owner_pid": os.getpid(), "partial": str(partial), "argv": argv,
                                 "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    t0, ru0 = time.time(), resource.getrusage(resource.RUSAGE_CHILDREN)
    prov = {"run_id": run_id, "kind": "basalt_conversion", "argv": argv, "cwd": str(converter_tree), "name": name,
            "checkpoint_dir": str(checkpoint_dir), "preflight": pre, "log": str(log), "python": sys.version.split()[0],
            "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t0))}
    child = None

    def _abort(state, msg):
        if partial.exists():
            partial.unlink()
        _write_json_atomic(journal, {"run_id": run_id, "state": state, "owner_pid": os.getpid(), "partial": str(partial), "argv": argv, "detail": msg})
        raise ConversionError(f"{state}: {msg}")

    old = signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt("SIGTERM")))
    try:
        with open(log, "wb") as lf:
            child = subprocess.Popen(argv, cwd=str(converter_tree), stdout=lf, stderr=subprocess.STDOUT)
            try:
                rc = child.wait(timeout=timeout_s)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
                _abort("failed", f"converter exceeded {timeout_s} s")
        ru1 = resource.getrusage(resource.RUSAGE_CHILDREN)
        prov.update(returncode=rc, duration_s=round(time.time() - t0, 2),
                    child_cpu_s=round(ru1.ru_utime + ru1.ru_stime - ru0.ru_utime - ru0.ru_stime, 2),
                    child_max_rss_bytes=ru1.ru_maxrss if sys.platform == "darwin" else ru1.ru_maxrss * 1024)
        if rc != 0:
            _abort("failed", f"converter exited {rc}; see {log}")
        if not partial.exists() or partial.stat().st_size == 0:
            _abort("failed", "converter reported success but produced no output")
        v = (_verifier or verify_native_artifact)(partial, tools_dir=tools_dir, source_dir=source_dir_for_verify or checkpoint_dir,
                                                  deep=deep_verify, out_json=run_dir / f"inspection-{run_id}.json") if verify else {"ok": None, "skipped": True}
        prov["verification"] = v
        if verify and not v["ok"]:
            _abort("failed", f"artifact verification failed: {v.get('failed_checks') or v.get('stderr_tail')}")
        fd = os.open(partial, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        prov.update(sha256=sha256_file(partial), bytes=partial.stat().st_size, output=str(out))
        try:
            os.link(partial, out)          # atomic and refuses to replace an existing artifact
        except FileExistsError:
            _abort("failed", f"{out} appeared during conversion; not replaced")
        partial.unlink()
        prov["finished"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        _write_json_atomic(out.with_name(out.name + ".provenance.json"), prov)
        _write_json_atomic(journal, {"run_id": run_id, "state": "completed", "owner_pid": os.getpid(), "output": str(out), "sha256": prov["sha256"]})
        if ledger_path:
            ledger.append_run(" ".join(argv), {"checkpoint": str(checkpoint_dir)}, {"basalt_base": base_rev or "unverified"},
                              {"pack": str(out), "sha256": prov["sha256"], "bytes": prov["bytes"]}, prov["duration_s"], "completed", ledger_path=ledger_path)
        return prov
    except ConversionError:
        raise
    except Exception as e:  # noqa: BLE001 - any other failure must not leave a partial behind
        if child and child.poll() is None:
            child.kill()
        _abort("failed", f"{type(e).__name__}: {e}")
    except KeyboardInterrupt as e:
        if child and child.poll() is None:
            child.terminate()
            try:
                child.wait(30)
            except subprocess.TimeoutExpired:
                child.kill()
        _abort("interrupted", str(e) or "KeyboardInterrupt")
    finally:
        signal.signal(signal.SIGTERM, old)


def _main(argv=None):
    """CLI: `export.py convert --lock pins/radixark-repro.lock --checkpoint DIR --out PACK --run-dir DIR [--hash-sources]`.
    The converter revision, patch series and source manifest come from the lock file, so the run is tied to a profile."""
    import argparse
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import lockfiles  # noqa: PLC0415
    ap = argparse.ArgumentParser(prog="export.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("convert")
    c.add_argument("--lock", default=str(lockfiles.PINS / "radixark-repro.lock"))
    c.add_argument("--checkpoint", required=True)
    c.add_argument("--out", required=True)
    c.add_argument("--run-dir", required=True)
    c.add_argument("--name", default="qwen4-35b-a3b-radixark-nvfp4")
    c.add_argument("--converter-tree", default=str(lockfiles.ROOT / "third_party" / "basalt-patched"))
    c.add_argument("--pristine-tree", default=str(lockfiles.ROOT / "third_party" / "basalt"))
    c.add_argument("--hash-sources", action="store_true")
    c.add_argument("--with-vision", action="store_true")
    c.add_argument("--workers", type=int, default=16)
    c.add_argument("--ledger", default=None)
    a = ap.parse_args(argv)
    _, comps = lockfiles.parse_lock(a.lock)
    patches = [lockfiles.ROOT / v["file"] for k, v in sorted(comps.items()) if v.get("kind") == "patch"]
    src = next(v for v in comps.values() if v.get("kind") == "hf-model" and v.get("local_path"))
    prov = convert_to_basalt(a.checkpoint, a.out, converter_tree=a.converter_tree, tools_dir=pathlib.Path(a.pristine_tree) / "tools",
                             name=a.name, run_dir=a.run_dir, pristine_tree=a.pristine_tree, base_rev=comps["basalt"]["rev"],
                             patch_files=patches, manifest=lockfiles.ROOT / src["manifest"], hash_sources=a.hash_sources,
                             workers=a.workers, no_vision=not a.with_vision, ledger_path=a.ledger)
    print(json.dumps({k: prov[k] for k in ("sha256", "bytes", "duration_s", "child_max_rss_bytes", "output")}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(_main())
