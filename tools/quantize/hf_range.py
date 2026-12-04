"""Bounded HTTP range reads of safetensors tensors from the Hugging Face Hub, at an immutable revision.

Only the 8-byte length, the JSON header and the requested byte span are transferred. Reads are capped by
`max_bytes` and cached on disk under work/range_cache (git-ignored), keyed by repo, revision, file and span.
Also provides the same tensor access for local safetensors files so tests can use either source.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import struct
import urllib.request

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
CACHE = ROOT / "work" / "range_cache"
DEFAULT_MAX_BYTES = 256 * 1024 * 1024
_ST = {"F64": np.float64, "F32": np.float32, "F16": np.float16, "I64": np.int64, "I32": np.int32, "I16": np.int16,
       "I8": np.int8, "U8": np.uint8, "BOOL": np.bool_}


def _get(url: str, start: int, end: int) -> bytes:
    req = urllib.request.Request(url, headers={"Range": f"bytes={start}-{end - 1}"})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read()
    if len(data) != end - start:
        raise IOError(f"range {start}-{end} of {url}: got {len(data)} bytes")
    return data


def to_float32(raw: bytes, dtype: str, shape: list[int]) -> np.ndarray:
    """Decode raw safetensors bytes. BF16 is widened exactly; F8_E4M3 is widened with ml_dtypes."""
    if dtype == "BF16":
        u = np.frombuffer(raw, np.uint16).astype(np.uint32) << 16
        return u.view(np.float32).reshape(shape)
    if dtype == "F8_E4M3":
        import ml_dtypes
        return np.frombuffer(raw, np.uint8).view(ml_dtypes.float8_e4m3fn).astype(np.float32).reshape(shape)
    return np.frombuffer(raw, _ST[dtype]).reshape(shape)


class RemoteSafetensors:
    def __init__(self, repo: str, revision: str, filename: str, max_bytes: int = DEFAULT_MAX_BYTES):
        if len(revision) != 40:
            raise ValueError("an immutable 40-hex revision is required")
        self.url = f"https://huggingface.co/{repo}/resolve/{revision}/{filename}"
        self.key = f"{repo.replace('/', '__')}@{revision}/{filename}"
        self.max_bytes = max_bytes
        CACHE.joinpath(self.key.rsplit("/", 1)[0]).mkdir(parents=True, exist_ok=True)
        n = struct.unpack("<Q", self._read(0, 8, cache=True))[0]
        self.header = json.loads(self._read(8, 8 + n, cache=True))
        self.base = 8 + n
        self.header.pop("__metadata__", None)

    def _read(self, start: int, end: int, cache: bool = False) -> bytes:
        if end - start > self.max_bytes:
            raise ValueError(f"read of {end - start} bytes exceeds max_bytes={self.max_bytes}")
        p = CACHE / (self.key.replace("/", "__") + f".{start}-{end}")
        if p.exists():
            return p.read_bytes()
        data = _get(self.url, start, end)
        p.write_bytes(data)
        return data

    def info(self, name: str) -> dict:
        return self.header[name]

    def read_raw(self, name: str, row_start: int = 0, row_end: int | None = None) -> tuple[bytes, str, list[int]]:
        """Raw bytes of a slice along dim 0 of tensor `name`."""
        e = self.header[name]
        a, b = e["data_offsets"]
        shape = list(e["shape"]) or [1]
        rows = shape[0]
        row_end = rows if row_end is None else row_end
        rb = (b - a) // rows
        raw = self._read(self.base + a + row_start * rb, self.base + a + row_end * rb)
        return raw, e["dtype"], ([row_end - row_start] + shape[1:]) if e["shape"] else []

    def read(self, name: str, row_start: int = 0, row_end: int | None = None) -> np.ndarray:
        raw, dt, shape = self.read_raw(name, row_start, row_end)
        return to_float32(raw, dt, shape)


class LocalSafetensors:
    """Same interface over a local file (memory-mapped; reads only the requested span)."""

    def __init__(self, path):
        self.path = pathlib.Path(path)
        with open(self.path, "rb") as f:
            n = struct.unpack("<Q", f.read(8))[0]
            self.header = json.loads(f.read(n))
        self.base = 8 + n
        self.header.pop("__metadata__", None)

    def info(self, name):
        return self.header[name]

    def read_raw(self, name, row_start=0, row_end=None):
        e = self.header[name]
        a, b = e["data_offsets"]
        shape = list(e["shape"]) or [1]
        rows = shape[0]
        row_end = rows if row_end is None else row_end
        rb = (b - a) // rows
        with open(self.path, "rb") as f:
            f.seek(self.base + a + row_start * rb)
            raw = f.read((row_end - row_start) * rb)
        return raw, e["dtype"], ([row_end - row_start] + shape[1:]) if e["shape"] else []

    def read(self, name, row_start=0, row_end=None):
        raw, dt, shape = self.read_raw(name, row_start, row_end)
        return to_float32(raw, dt, shape)


def sha256_hex(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()
