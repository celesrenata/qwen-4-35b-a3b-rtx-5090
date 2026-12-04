#!/usr/bin/env python3
"""Checkpoint_Inspector: header-only per-tensor forensics (Requirements 3, 4, 5.4).

Import as `foxfire_inspect.inspect` after `import foxfire_env` (the alias avoids shadowing stdlib `inspect`).
Orchestrates tools/recon/fetch_headers.py (range requests) and tools/recon/inventory.py (cat/nbytes).
Only the 8-byte length prefix and the JSON header of each shard are requested; no tensor bytes are read.
"""
from __future__ import annotations

import sys as _sys
import os as _os
if __name__ == "__main__":  # running as a script puts this dir first on sys.path and would shadow stdlib inspect
    _here = _os.path.dirname(_os.path.abspath(__file__))
    _sys.path[:] = [p for p in _sys.path if _os.path.abspath(p or ".") != _here]

import argparse
import collections
import dataclasses
import json
import math
import pathlib
import struct
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Callable, Iterable, Literal

_TOOLS = pathlib.Path(__file__).resolve().parent.parent
if str(_TOOLS / "recon") not in sys.path:
    sys.path.append(str(_TOOLS / "recon"))
import fetch_headers  # noqa: E402  (tools/recon)
import inventory  # noqa: E402  (tools/recon)

ROOT = _TOOLS.parent
RAW_DIR = ROOT / "recon" / "raw"
HF = "https://huggingface.co"
GIB = 2 ** 30
VERIFICATION = ("verified", "computed", "measured", "unverified")
SCALE_SUFFIXES = (".weight_scale_2", ".weight_scale", ".input_scale")
NVFP4_BLOCK = 16


# --------------------------------------------------------------------------- errors


class HeaderFetchError(RuntimeError):
    """A shard (or metadata file) could not be fetched after bounded retries."""

    def __init__(self, shard: str, url: str, attempts: int, cause: BaseException):
        self.shard, self.url, self.attempts, self.cause = shard, url, attempts, cause
        status = getattr(cause, "code", None)
        super().__init__(
            f"failed to fetch header for shard {shard!r} from {url} after {attempts} attempts"
            f"{f' (HTTP {status})' if status else ''}: {cause}"
        )


# --------------------------------------------------------------------------- data model


@dataclass(frozen=True)
class TensorRecord:
    name: str
    shape: tuple[int, ...]
    dtype: str
    storage_bytes: int
    source_tensor: str | None
    quant_format: str | None
    block_size: int | None
    weight_scale: str | None
    weight_scale_2: str | None
    activation_scale: str | None
    residency: Literal["gpu", "host", "unused"]
    engine_format: str
    engine_supported: bool
    tied_to: str | None
    sensitivity: Literal["measured", "assumed"]
    verification: Literal["verified", "computed", "measured", "unverified"]
    # Extensions beyond the design sketch (Req 4.5, 4.8):
    group: str = ""
    repack_overhead_bytes: int = 0
    field_labels: dict = field(default_factory=dict)  # derived field -> verification label

    def to_json(self) -> str:
        d = dataclasses.asdict(self)
        d["shape"] = list(self.shape)
        return json.dumps(d, sort_keys=True, separators=(",", ":"))

    @staticmethod
    def from_json(s: str) -> "TensorRecord":
        d = json.loads(s)
        d["shape"] = tuple(d["shape"])
        return TensorRecord(**d)


@dataclass(frozen=True)
class ShardHeader:
    shard: str
    url: str
    header_bytes: int           # 8-byte prefix + JSON header
    data_section_bytes: int     # max data_offsets end
    tensors: dict               # name -> {"dtype","shape","data_offsets"}


@dataclass(frozen=True)
class InventoryTotals:
    disk_bytes: int
    gpu_resident_bytes: int
    host_resident_bytes: int
    unused_bytes: int
    data_section_bytes: int | None  # None when headers carry no offsets

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)


@dataclass(frozen=True)
class TempAllocationEstimate:
    load_mmap_min_bytes: int        # largest single tensor (mmap + lazy per-tensor read)
    load_full_shard_bytes: int      # largest shard read fully into RAM
    conversion_peak_bytes: int      # largest tensor dequantized to FP32 plus requantized output
    label: str = "computed"
    basis: str = ""

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)


# --------------------------------------------------------------------------- fetching


def _slug(repo: str) -> str:
    return repo.replace("/", "_")


def _retry(op: Callable, shard: str, url: str, attempts: int, backoff: float, sleep: Callable[[float], None]):
    last: BaseException | None = None
    for i in range(attempts):
        try:
            return op()
        except (urllib.error.URLError, OSError, ValueError, struct.error) as e:
            last = e
            if i + 1 < attempts:
                sleep(backoff * (2 ** i))
    raise HeaderFetchError(shard, url, attempts, last)  # type: ignore[arg-type]


def fetch_shard_header(repo: str, rev: str, shard: str, *, attempts: int = 4, backoff: float = 1.0,
                       sleep: Callable[[float], None] = time.sleep,
                       rng: Callable[[str, int, int], bytes] | None = None) -> ShardHeader:
    """Range-request the 8-byte length prefix and JSON header of one shard (keeps data_offsets)."""
    rng = rng or fetch_headers.rng
    url = f"{HF}/{repo}/resolve/{rev}/{shard}"

    def op():
        n = struct.unpack("<Q", rng(url, 0, 7))[0]
        raw = json.loads(rng(url, 8, 8 + n - 1))
        raw.pop("__metadata__", None)
        tensors = {k: {"dtype": v["dtype"], "shape": list(v["shape"]), "data_offsets": list(v["data_offsets"])}
                   for k, v in raw.items()}
        data = max((v["data_offsets"][1] for v in tensors.values()), default=0)
        return ShardHeader(shard, url, 8 + n, data, tensors)

    return _retry(op, shard, url, attempts, backoff, sleep)


def _cached_json(path: pathlib.Path, url: str, shard: str, attempts: int, backoff: float, sleep):
    if path.exists():
        return json.loads(path.read_text())

    def op():
        with urllib.request.urlopen(url, timeout=60) as r:
            return json.loads(r.read())

    data = _retry(op, shard, url, attempts, backoff, sleep)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))
    return data


def fetch_checkpoint_headers(repo: str, rev: str, *, raw_dir: pathlib.Path = RAW_DIR, attempts: int = 4,
                             backoff: float = 1.0, sleep: Callable[[float], None] = time.sleep,
                             rng: Callable[[str, int, int], bytes] | None = None,
                             workers: int = 8) -> tuple[list[ShardHeader], dict]:
    """Fetch (or load from cache under recon/raw/<repo>/) every shard header plus config metadata.

    Raises HeaderFetchError naming the failing shard and URL once retries are exhausted.
    Returns (shard_headers, metadata) where metadata holds index/config/quantization config when present.
    """
    from concurrent.futures import ThreadPoolExecutor

    base = raw_dir / _slug(repo)
    meta: dict = {}
    idx_url = f"{HF}/{repo}/resolve/{rev}/model.safetensors.index.json"
    idx = _cached_json(base / "model.safetensors.index.json", idx_url, "model.safetensors.index.json",
                       attempts, backoff, sleep)
    meta["index"] = idx
    for name in ("config.json", "hf_quant_config.json"):
        try:
            meta[name] = _cached_json(base / name, f"{HF}/{repo}/resolve/{rev}/{name}", name, attempts, backoff, sleep)
        except HeaderFetchError as e:
            if getattr(e.cause, "code", None) != 404:
                raise
    shards = sorted(set(idx["weight_map"].values()))
    cache = base / "headers"

    def one(s: str) -> ShardHeader:
        p = cache / f"{s}.json"
        if p.exists():
            d = json.loads(p.read_text())
            if d.get("revision") == rev:
                return ShardHeader(s, d["url"], d["header_bytes"], d["data_section_bytes"], d["tensors"])
        h = fetch_shard_header(repo, rev, s, attempts=attempts, backoff=backoff, sleep=sleep, rng=rng)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"revision": rev, "url": h.url, "header_bytes": h.header_bytes,
                                 "data_section_bytes": h.data_section_bytes, "tensors": h.tensors}))
        return h

    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(one, shards)), meta


def headers_from_hdr_json(path: str | pathlib.Path) -> list[ShardHeader]:
    """Adapt an existing recon/raw/hdr_*.json (no data_offsets) into ShardHeaders; sizes derive from dtype/shape."""
    t = inventory.load(path)
    by_shard: dict[str, dict] = collections.defaultdict(dict)
    for n, v in t.items():
        by_shard[v.get("shard", "?")][n] = {"dtype": v["dtype"], "shape": list(v["shape"]), "data_offsets": None}
    return [ShardHeader(s, "", 0, sum(inventory.nbytes(v) for v in ts.values()), ts) for s, ts in sorted(by_shard.items())]


# --------------------------------------------------------------------------- record building


def _tensor_bytes(v: dict) -> int:
    off = v.get("data_offsets")
    return off[1] - off[0] if off else inventory.nbytes(v)


def _strip_scale(name: str) -> str | None:
    for suf in SCALE_SUFFIXES:
        if name.endswith(suf):
            return name[: -len(suf)] + ".weight"
    return None


def _quant_format(name: str, v: dict, names: set[str]) -> str | None:
    if not name.endswith(".weight"):
        return None
    stem = name[: -len(".weight")]
    has_scale = stem + ".weight_scale" in names
    if v["dtype"] == "U8" and has_scale:
        return "nvfp4"
    if v["dtype"] == "F8_E4M3" and has_scale:
        return "fp8_e4m3"
    return None


def _residency(group: str, name: str) -> str:
    if group == "vision" or name.endswith(".input_scale"):
        return "unused"
    if group == "ple.ngram_table":
        return "host"
    return "gpu"


def _sensitivity(group: str) -> str:
    # No sensitivity measurements exist yet in this spec (no GPU); every classification is assumed.
    return "assumed"


def build_records(headers: Iterable[ShardHeader], base_names: Iterable[str] | None = None) -> list[TensorRecord]:
    """Turn shard headers into TensorRecords. `base_names` is the base checkpoint's tensor-name set."""
    flat: dict[str, dict] = {}
    for h in headers:
        flat.update(h.tensors)
    names = set(flat)
    base = set(base_names) if base_names is not None else None
    out = []
    for name in sorted(flat):
        v = flat[name]
        group = inventory.cat(name)
        qf = _quant_format(name, v, names)
        stem = name[: -len(".weight")] if name.endswith(".weight") else None
        ws = stem + ".weight_scale" if qf and stem + ".weight_scale" in names else None
        ws2 = stem + ".weight_scale_2" if qf and stem + ".weight_scale_2" in names else None
        act = stem + ".input_scale" if qf and stem + ".input_scale" in names else None
        src: str | None = None
        if base is not None:
            parent = _strip_scale(name)
            src = name if name in base else (parent if parent in base else None)
        res = _residency(group, name)
        labels = {
            "storage_bytes": "verified" if v.get("data_offsets") else "computed",
            "quant_format": "computed", "block_size": "computed", "residency": "computed",
            "engine_format": "unverified", "engine_supported": "unverified",
            "sensitivity": "unverified",
            "source_tensor": "verified" if base is not None else "unverified",
        }
        out.append(TensorRecord(
            name=name, shape=tuple(v["shape"]), dtype=v["dtype"], storage_bytes=_tensor_bytes(v),
            source_tensor=src, quant_format=qf, block_size=NVFP4_BLOCK if qf == "nvfp4" else None,
            weight_scale=ws, weight_scale_2=ws2, activation_scale=act, residency=res,  # type: ignore[arg-type]
            engine_format=(qf or v["dtype"].lower()), engine_supported=(res != "unused"),
            tied_to=None, sensitivity=_sensitivity(group), verification="computed", group=group,
            repack_overhead_bytes=0, field_labels=labels,
        ))
    return out


def mark_tied(records: list[TensorRecord], config: dict | None) -> list[TensorRecord]:
    """Record lm_head <-> token embedding tying when config.json declares tie_word_embeddings (Req 4.5)."""
    cfg = (config or {})
    cfg = cfg.get("text_config", cfg)
    if not cfg.get("tie_word_embeddings"):
        return records
    emb = "model.language_model.embed_tokens.weight"
    return [dataclasses.replace(r, tied_to=emb) if r.name == "lm_head.weight" else r for r in records]


# --------------------------------------------------------------------------- totals / estimates


def compute_totals(records: Iterable[TensorRecord], headers: Iterable[ShardHeader] | None = None) -> InventoryTotals:
    """Disk_Bytes and GPU_Resident_Bytes are reported separately (Req 4.7); tied tensors count once on GPU."""
    recs = list(records)
    disk = sum(r.storage_bytes for r in recs)
    gpu = sum(r.storage_bytes for r in recs if r.residency == "gpu" and r.tied_to is None)
    host = sum(r.storage_bytes for r in recs if r.residency == "host")
    unused = sum(r.storage_bytes for r in recs if r.residency == "unused")
    ds = None
    if headers is not None:
        hs = list(headers)
        ds = sum(h.data_section_bytes for h in hs)
    return InventoryTotals(disk, gpu, host, unused, ds)


def verify_header_sum(records: Iterable[TensorRecord], headers: Iterable[ShardHeader]) -> None:
    """Req 3.6: sum of per-tensor storage bytes must equal the sum of data-section sizes."""
    total = sum(r.storage_bytes for r in records)
    ds = sum(h.data_section_bytes for h in headers)
    if total != ds:
        raise AssertionError(f"per-tensor storage sum {total} != data-section sum {ds}")


def estimate_temp_allocations(records: Iterable[TensorRecord], headers: Iterable[ShardHeader] | None = None) -> TempAllocationEstimate:
    """Req 5.4. Load: mmap needs the largest tensor; a non-mmap reader needs the largest shard.
    Conversion: largest tensor dequantized to FP32 (4 B/element; nvfp4 packs 2 elements per byte)
    plus an output buffer the size of the source tensor."""
    recs = list(records)
    largest = max((r.storage_bytes for r in recs), default=0)
    if headers is not None:
        shard_max = max((h.header_bytes + h.data_section_bytes for h in headers), default=0)
    else:
        shard_max = 0
    peak = 0
    for r in recs:
        elems = math.prod(r.shape) if r.shape else 1
        if r.quant_format == "nvfp4":
            elems *= 2
        peak = max(peak, elems * 4 + r.storage_bytes)
    return TempAllocationEstimate(largest, shard_max, peak, "computed",
                                  "mmap=largest tensor; full-read=largest shard; convert=FP32 dequant + source-size output")


# --------------------------------------------------------------------------- JSON Lines + Markdown


def write_jsonl(records: Iterable[TensorRecord], path: str | pathlib.Path) -> None:
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w") as f:
        for r in records:
            f.write(r.to_json() + "\n")


def read_jsonl(path: str | pathlib.Path) -> list[TensorRecord]:
    with pathlib.Path(path).open() as f:
        return [TensorRecord.from_json(line) for line in f if line.strip()]


def render_markdown(title: str, records: Iterable[TensorRecord], totals: InventoryTotals,
                    temp: TempAllocationEstimate | None = None) -> str:
    recs = list(records)
    by: dict[str, list[TensorRecord]] = collections.defaultdict(list)
    for r in recs:
        by[r.group].append(r)
    lines = [f"## {title}", "",
             f"- Disk_Bytes: {totals.disk_bytes} ({totals.disk_bytes / GIB:.3f} GiB) [computed]",
             f"- GPU_Resident_Bytes: {totals.gpu_resident_bytes} ({totals.gpu_resident_bytes / GIB:.3f} GiB) [computed]",
             f"- Host-resident: {totals.host_resident_bytes / GIB:.3f} GiB; unused at runtime: {totals.unused_bytes / GIB:.3f} GiB"]
    if temp:
        lines.append(f"- Temp allocation (load, mmap): {temp.load_mmap_min_bytes / GIB:.3f} GiB; "
                     f"(load, full shard): {temp.load_full_shard_bytes / GIB:.3f} GiB; "
                     f"(conversion peak): {temp.conversion_peak_bytes / GIB:.3f} GiB [{temp.label}]")
    lines += ["", "| group | tensors | dtypes | quant formats | residency | bytes (GiB) | sensitivity |", "|---|---:|---|---|---|---:|---|"]
    for g in sorted(by, key=lambda k: -sum(r.storage_bytes for r in by[k])):
        rs = by[g]
        lines.append(f"| {g} | {len(rs)} | {', '.join(sorted({r.dtype for r in rs}))} | "
                     f"{', '.join(sorted({r.quant_format or '-' for r in rs}))} | "
                     f"{', '.join(sorted({r.residency for r in rs}))} | "
                     f"{sum(r.storage_bytes for r in rs) / GIB:.4f} | {rs[0].sensitivity} |")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- orchestration / CLI


def inspect_checkpoint(repo: str, rev: str, *, base_names: Iterable[str] | None = None, raw_dir: pathlib.Path = RAW_DIR,
                       out_dir: pathlib.Path | None = None, **fetch_kw):
    """Fetch headers (range requests, cached), build records, verify the header-sum property, write JSONL."""
    headers, meta = fetch_checkpoint_headers(repo, rev, raw_dir=raw_dir, **fetch_kw)
    recs = mark_tied(build_records(headers, base_names), meta.get("config.json"))
    verify_header_sum(recs, headers)
    totals = compute_totals(recs, headers)
    temp = estimate_temp_allocations(recs, headers)
    out = (out_dir or raw_dir) / f"inventory_{_slug(repo)}.jsonl"
    write_jsonl(recs, out)
    return recs, totals, temp, out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Header-only checkpoint tensor inventory (no weight bytes downloaded)")
    ap.add_argument("repo")
    ap.add_argument("revision")
    ap.add_argument("--base-hdr", help="recon/raw/hdr_base.json to resolve source tensor identities")
    ap.add_argument("--markdown", action="store_true")
    a = ap.parse_args(argv)
    base = inventory.load(a.base_hdr).keys() if a.base_hdr else None
    try:
        recs, totals, temp, out = inspect_checkpoint(a.repo, a.revision, base_names=base)
    except HeaderFetchError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        print(f"  shard={e.shard} url={e.url}", file=sys.stderr)
        return 2
    print(f"wrote {out} ({len(recs)} tensors)")
    print(f"Disk_Bytes={totals.disk_bytes} GPU_Resident_Bytes={totals.gpu_resident_bytes}")
    if a.markdown:
        print(render_markdown(a.repo, recs, totals, temp))
    return 0


if __name__ == "__main__":
    sys.exit(main())
