"""Unit tests for foxfire_inspect.inspect (Task 4.1). Offline: range fetches are faked, no weight bytes involved."""
import json, struct, urllib.error
import pytest
from foxfire_inspect import inspect as ins


def _shard_bytes(tensors):
    hdr, off = {}, 0
    for n, (dt, shape, size) in tensors.items():
        hdr[n] = {"dtype": dt, "shape": shape, "data_offsets": [off, off + size]}
        off += size
    j = json.dumps(hdr).encode()
    return struct.pack("<Q", len(j)) + j


def _rng_for(blob, calls):
    def rng(url, a, b):
        calls.append((a, b))
        return blob[a:b + 1]
    return rng


TENSORS = {
    "model.language_model.layers.0.mlp.experts.0.up_proj.weight": ("U8", [4, 8], 32),
    "model.language_model.layers.0.mlp.experts.0.up_proj.weight_scale": ("F8_E4M3", [4, 1], 4),
    "model.language_model.layers.0.mlp.experts.0.up_proj.weight_scale_2": ("F32", [], 4),
    "model.language_model.layers.0.mlp.experts.0.up_proj.input_scale": ("F32", [], 4),
    "lm_head.weight": ("BF16", [2, 2], 8),
}


def test_header_only_ranges_and_records():
    calls = []
    blob = _shard_bytes(TENSORS)
    h = ins.fetch_shard_header("r/x", "rev", "s.safetensors", rng=_rng_for(blob, calls))
    assert calls == [(0, 7), (8, len(blob) - 1)]  # prefix + header only
    recs = ins.build_records([h], base_names=["lm_head.weight"])
    q = next(r for r in recs if r.name.endswith("up_proj.weight"))
    assert q.quant_format == "nvfp4" and q.block_size == 16
    assert q.weight_scale.endswith("weight_scale") and q.activation_scale.endswith("input_scale")
    ins.verify_header_sum(recs, [h])
    t = ins.compute_totals(recs, [h])
    assert t.disk_bytes == t.data_section_bytes == 52
    assert t.gpu_resident_bytes == 52 - 4  # input_scale unused
    assert next(r for r in recs if r.name == "lm_head.weight").source_tensor == "lm_head.weight"


def test_jsonl_round_trip(tmp_path):
    h = ins.fetch_shard_header("r/x", "rev", "s", rng=_rng_for(_shard_bytes(TENSORS), []))
    recs = ins.build_records([h])
    ins.write_jsonl(recs, tmp_path / "i.jsonl")
    assert ins.read_jsonl(tmp_path / "i.jsonl") == recs


def test_retry_then_report_failing_shard_and_url():
    sleeps = []

    def bad(url, a, b):
        raise urllib.error.HTTPError(url, 503, "busy", {}, None)

    with pytest.raises(ins.HeaderFetchError) as e:
        ins.fetch_shard_header("r/x", "rev", "bad.safetensors", attempts=3, backoff=0.5, sleep=sleeps.append, rng=bad)
    assert e.value.shard == "bad.safetensors" and "resolve/rev/bad.safetensors" in e.value.url
    assert sleeps == [0.5, 1.0]
