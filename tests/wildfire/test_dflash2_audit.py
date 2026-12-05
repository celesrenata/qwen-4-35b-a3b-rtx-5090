"""dflash2_audit on a tiny synthetic checkpoint and BASALTMF pack: equal tensors pass; a flipped byte, a swapped pair of tensors, a
transposed shape, a wrong target id and a non-BF16 dtype each fail with a named finding. Plus the rounding replicas and, when the
real pack is present, the real audit."""
import copy
import hashlib
import json
import pathlib
import struct
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import dflash2_audit as da  # noqa: E402
import pack_equiv as pe  # noqa: E402

ALIGN = 2 << 20
CFG = {"hidden_size": 32, "vocab_size": 6, "num_hidden_layers": 1, "intermediate_size": 16, "num_attention_heads": 2,
       "num_key_value_heads": 1, "head_dim": 8, "sliding_window": 64, "is_causal": True, "rope_theta": 10000000, "rms_norm_eps": 1e-06,
       "dflash_config": {"block_size": 4, "target_layer_ids": [1, 2], "mask_token_id": 5, "conv_kernel_size": 2, "conv_group_size": 16,
                         "selector_rank": 4, "selector_top_k": 2}}


def bf16_bytes(rng, n):
    return (rng.standard_normal(n).astype(np.float32).view(np.uint32) >> 16).astype(np.uint16).tobytes()


def write_checkpoint(d, dtype_override=None):
    rng = np.random.default_rng(3)
    shapes = da.expected_shapes(CFG)
    head, blob, off = {}, b"", 0
    for name in sorted(shapes):
        raw = bf16_bytes(rng, int(np.prod(shapes[name])))
        dt = (dtype_override or {}).get(name, "BF16")
        head[name] = {"dtype": dt, "shape": shapes[name], "data_offsets": [off, off + len(raw)]}
        blob += raw
        off += len(raw)
    h = json.dumps(head).encode()
    d.mkdir(exist_ok=True)
    (d / "model.safetensors").write_bytes(struct.pack("<Q", len(h)) + h + blob)
    (d / "config.json").write_text(json.dumps(CFG))
    return head


def build_meta(d, mutate=None):
    head, base = da.st_header(d / "model.safetensors")
    dc = CFG["dflash_config"]
    rec = {"section": "dflash2", "format": "safetensors", "bytes": (d / "model.safetensors").stat().st_size, "layers": 1,
           "block": 4, "mask_token_id": 5, "target_layers": list(dc["target_layer_ids"]), "window": 64, "causal": True, "heads": 2,
           "kv_heads": 1, "head_dim": 8, "ff": 16, "rope_theta": 10000000.0, "eps": 1e-06, "conv_group": 16, "rank": 4, "top_k": 2,
           "tensors": {n: {"shape": h["shape"], "offset": base + h["data_offsets"][0], "bytes": h["data_offsets"][1] - h["data_offsets"][0]}
                       for n, h in head.items()}}
    if mutate:
        mutate(rec)
    return rec


def write_pack(path, section_bytes, rec, flip_at=None):
    if flip_at is not None:
        section_bytes = bytearray(section_bytes)
        section_bytes[flip_at] ^= 0x01
        section_bytes = bytes(section_bytes)
    meta = json.dumps({"dflash2": rec, "tensors": {}}).encode()
    sections = [("dflash2", section_bytes), ("meta", meta)]
    entries, body, off = [], b"", pe.HEADER_BYTES
    for name, data in sections:
        off = (off + ALIGN - 1) // ALIGN * ALIGN
        body += b"\0" * (off - pe.HEADER_BYTES - len(body)) + data
        # the stored table hash is that of the ORIGINAL bytes, as the converter wrote it, so a later flip is a real corruption
        entries.append(pe.ENTRY.pack(name.encode(), off, len(data), hashlib.sha256(data).digest(), b""))
        off += len(data)
    head = pe.HEADER.pack(pe.MAGIC, 2, len(entries), off, b"") + b"".join(entries)
    path.write_bytes(head + b"\0" * (pe.HEADER_BYTES - len(head)) + body)
    return path


def run(tmp_path, mutate=None, flip_at=None, swap=None, dtype_override=None):
    ck = tmp_path / "ck"
    write_checkpoint(ck, dtype_override)
    rec = build_meta(ck, mutate)
    if swap:
        a, b = swap
        rec["tensors"][a]["offset"], rec["tensors"][b]["offset"] = rec["tensors"][b]["offset"], rec["tensors"][a]["offset"]
    pack = write_pack(tmp_path / "pack", (ck / "model.safetensors").read_bytes(), rec, flip_at)
    return da.audit_tensors(pack, ck)


def kinds(findings):
    return {(f["check"], f["tensor"]) for f in findings}


def test_equal_tensors_pass(tmp_path):
    rep, findings = run(tmp_path)
    assert findings == [] and rep["tensor_count"] == rep["equal_count"] == len(da.expected_shapes(CFG))


def test_one_flipped_byte_is_named(tmp_path):
    ck = tmp_path / "ck"
    write_checkpoint(ck)
    head, base = da.st_header(ck / "model.safetensors")
    pos = base + head["layers.0.self_attn.q_proj.weight"]["data_offsets"][0] + 3
    rep, findings = run(tmp_path, flip_at=pos)
    assert ("bytes", "layers.0.self_attn.q_proj.weight") in kinds(findings)
    assert ("bytes", "(section)") in kinds(findings)
    assert rep["equal_count"] == rep["tensor_count"] - 1


def test_swapped_pair_of_tensors_is_named(tmp_path):
    a, b = "layers.0.self_attn.k_proj.weight", "layers.0.self_attn.v_proj.weight"   # same shape: only bytes and offsets reveal it
    _, findings = run(tmp_path, swap=(a, b))
    k = kinds(findings)
    assert ("offset", a) in k and ("offset", b) in k and ("bytes", a) in k


def test_transposed_shape_is_named(tmp_path):
    def mut(rec):
        rec["tensors"]["layers.0.mlp.gate_proj.weight"]["shape"] = [32, 16]   # [in, out] instead of [out, in]
    _, findings = run(tmp_path, mutate=mut)
    assert ("shape", "layers.0.mlp.gate_proj.weight") in kinds(findings)


def test_wrong_target_id_is_named(tmp_path):
    def mut(rec):
        rec["target_layers"] = [1, 3]
    _, findings = run(tmp_path, mutate=mut)
    assert ("meta", "target_layers") in kinds(findings)


def test_non_bf16_dtype_is_named(tmp_path):
    _, findings = run(tmp_path, dtype_override={"fc.weight": "F16"})
    assert ("dtype", "fc.weight") in kinds(findings)


def test_missing_and_extra_names_are_named(tmp_path):
    def mut(rec):
        rec["tensors"]["layers.0.extra"] = rec["tensors"].pop("norm.weight")
    _, findings = run(tmp_path, mutate=mut)
    assert ("mapping", "(meta)") in kinds(findings)


def test_unaligned_offset_is_named(tmp_path):
    def mut(rec):
        rec["tensors"]["norm.weight"]["offset"] += 1
    _, findings = run(tmp_path, mutate=mut)
    assert ("alignment", "norm.weight") in kinds(findings)


def test_engine_consumption_equals_reference_out_in_for_every_matrix():
    exp, eng = da.expected_shapes(CFG), da.engine_consumption(CFG)
    assert eng and all(tuple(exp[n]) == tuple(eng[n]) for n in eng)
    bad = copy.deepcopy(eng)
    bad["layers.0.self_attn.o_proj.weight"] = tuple(reversed(bad["layers.0.self_attn.o_proj.weight"]))
    assert any(tuple(exp[n]) != tuple(bad[n]) for n in bad)


def test_expected_shapes_for_the_pinned_config():
    cfg = json.loads((ROOT / "work" / "dflash2" / "config.json").read_text()) if (ROOT / "work" / "dflash2" / "config.json").is_file() else None
    if cfg is None:
        pytest.skip("work/dflash2 absent")
    s = da.expected_shapes(cfg)
    assert len(s) == 81
    assert s["fc.weight"] == [2048, 10240] and s["layers.0.attention_conv.base_kernel"] == [2, 2, 2048]
    assert s["layers.0.attention_conv.kernel_projection.weight"] == [512, 2048]
    assert s["layers.4.mlp.down_proj.weight"] == [2048, 6144] and s["candidate_selector.successor_codebook"] == [248320, 256]


# ---- the rounding replicas --------------------------------------------------------------------------------------------------
def test_q8_0_hand_block():
    x = np.zeros(32, dtype=np.float32)
    x[0], x[1], x[2] = 127.0, -63.5, 0.5          # d = 1.0 exactly: q = 127, -64 (half away from zero), 1 (0.5 rounds away)
    out = da.q8_0_roundtrip(x)
    assert out[0] == 127.0 and out[1] == -64.0 and out[2] == 1.0 and not out[3:].any()


def test_q8_0_error_bound_and_zero_block():
    rng = np.random.default_rng(0)
    x = rng.standard_normal(32 * 64).astype(np.float32)
    err = np.abs(da.q8_0_roundtrip(x) - x).reshape(-1, 32).max(axis=1)
    amax = np.abs(x).reshape(-1, 32).max(axis=1)
    assert (err <= amax / 127.0 * 0.57 + 1e-6).all()   # half a step plus the fp16 rounding of the scale (up to 127 * 2^-11 steps)
    assert not da.q8_0_roundtrip(np.zeros(64, dtype=np.float32)).any()


def test_e2m1_code_thresholds():
    a = np.array([0, 0.25, 0.26, 0.75, 1.25, 1.26, 1.75, 2.5, 2.51, 3.5, 5.0, 5.1, 100], dtype=np.float32)
    assert da.e2m1_code(a).tolist() == [0, 0, 1, 2, 2, 3, 4, 4, 5, 6, 6, 7, 7]


def test_nvfp4_values_lie_on_the_scaled_grid_and_error_is_bounded():
    rng = np.random.default_rng(1)
    w = rng.standard_normal((128, 64)).astype(np.float32)
    out = da.nvfp4_roundtrip(w)
    rel = np.linalg.norm(out - w) / np.linalg.norm(w)
    assert 0.03 < rel < 0.2                         # FP4 with 16-value E4M3 scales: about 9 percent
    assert np.abs(out).max() <= np.abs(w).max() * 1.1
    assert not da.nvfp4_roundtrip(np.zeros((128, 64), dtype=np.float32)).any()
    assert np.array_equal(da.nvfp4_roundtrip(out), out), "rounding is idempotent on its own output grid"


def test_double_rounding_differs_from_direct_by_less_than_the_fp4_step():
    rng = np.random.default_rng(2)
    w = rng.standard_normal((128, 256)).astype(np.float32)
    q8 = da.q8_0_roundtrip(w.reshape(-1)).reshape(w.shape)
    dbl, direct = da.nvfp4_roundtrip(q8), da.nvfp4_roundtrip(w)
    assert da.err_stats(direct, dbl)["rel_frobenius"] < da.err_stats(w, direct)["rel_frobenius"]


# ---- the real pack ----------------------------------------------------------------------------------------------------------
REAL_PACK = ROOT / "work" / "packs" / "qwen4-radixark-nvfp4-text-dflash2.basalt"
REAL_CK = ROOT / "work" / "dflash2"


@pytest.mark.realweights
@pytest.mark.skipif(not (REAL_PACK.is_file() and (REAL_CK / "model.safetensors").is_file()), reason="R0D or the checkpoint absent")
def test_real_r0d_drafter_section_is_the_checkpoint_byte_for_byte():
    rep, findings = da.audit_tensors(REAL_PACK, REAL_CK)
    assert findings == []
    assert rep["tensor_count"] == rep["equal_count"] == 81
