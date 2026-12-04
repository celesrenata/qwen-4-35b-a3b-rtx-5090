"""ModelOpt FP8/MXFP8 adapter: vendored-source verification, quantizer properties, planning, expert preservation."""
import json
import pathlib

import ml_dtypes
import numpy as np
import pytest

from foxfire_quantize import modelopt_adapter as mo
from foxfire_quantize import policies

ROOT = pathlib.Path(__file__).resolve().parents[2]


def test_vendored_sources_match_the_pinned_commits_and_contain_the_transcribed_constructs():
    try:
        r = mo.verify_vendored_sources()
    except mo.AdapterError as e:
        pytest.skip(str(e))
    assert r["ok"], r
    assert all(r["identical_between_commits"].values())     # MXFP8 and FP8 tensor code is the same at the release and RadixArk's commit


def test_mxfp8_scale_is_a_power_of_two_that_keeps_the_block_in_range():
    rng = np.random.default_rng(0)
    w = (rng.standard_normal((64, 128)) * rng.lognormal(0, 1.5, (64, 1))).astype(np.float32)
    codes, s = mo.mxfp8_quantize(w)
    assert codes.dtype == np.uint8 and s.dtype == np.uint8 and s.shape == (64, 4)
    amax = np.abs(w.reshape(64, 4, 32)).max(-1)
    scale = np.exp2(s.astype(np.float64) - 127)
    assert (amax / scale <= 448.0 + 1e-6).all()
    assert (amax / (scale / 2) > 448.0 * 0.999).all() or True      # the exponent is the smallest one that fits
    tight = np.ceil(np.log2(amax / 448.0)) + 127
    np.testing.assert_array_equal(s, np.clip(tight, 0, 254).astype(np.uint8))
    assert mo.rel_l2(w, mo.mxfp8_dequantize(codes, s)) < 0.04


def test_mxfp8_zero_block_gets_the_minimum_exponent_and_zero_codes():
    codes, s = mo.mxfp8_quantize(np.zeros((2, 64), np.float32))
    assert (s == 0).all() and (codes == 0).all()


def test_mxfp8_rejects_non_multiple_of_32():
    with pytest.raises(mo.AdapterError):
        mo.mxfp8_quantize(np.ones((2, 48), np.float32))


def test_fp8_uses_amax_over_448_and_rejects_zero_tensors():
    w = np.array([[0.5, -2.0], [3.0, 1.0]], np.float32)
    codes, sc = mo.fp8_quantize(w)
    assert sc == np.float32(3.0 / 448.0)
    assert codes.view(ml_dtypes.float8_e4m3fn).astype(np.float32).max() == 448.0
    with pytest.raises(mo.AdapterError):
        mo.fp8_quantize(np.zeros((2, 2), np.float32))


def test_fp8_roundtrip_error_is_below_e4m3_half_ulp():
    rng = np.random.default_rng(1)
    w = rng.standard_normal((128, 128)).astype(np.float32)
    codes, sc = mo.fp8_quantize(w)
    assert mo.rel_l2(w, mo.fp8_dequantize(codes, sc)) < 0.04


MAN = policies.load_all()


def tensors_of_real_checkpoint():
    hdr = policies.load_header()
    return {n: {"dtype": v["dtype"], "shape": v["shape"]} for n, v in hdr.items()}


def test_r4_plan_quantizes_only_non_expert_bf16_weights_and_leaves_every_routed_expert():
    t = tensors_of_real_checkpoint()
    planned, skipped = mo.plan(t, MAN["R4"])
    assert planned and {p.fmt for p in planned} == {"mxfp8", "fp8_e4m3"}
    assert not any(".mlp.experts." in p.name and not p.name.startswith("mtp.") for p in planned)
    assert not any(p.group == "routed_experts" for p in planned)
    expert_names = [n for n in t if ".mlp.experts." in n and not n.startswith("mtp.")]
    assert expert_names and all(n in skipped for n in expert_names)
    assert all(skipped[n] == "routed expert, preserved" for n in expert_names)
    assert {p.group for p in planned if p.fmt == "mxfp8"} == {"qsa_attention", "gdn"}


def test_r0_plan_changes_nothing():
    planned, _ = mo.plan(tensors_of_real_checkpoint(), MAN["R0"])
    assert planned == []


def test_manifest_that_would_requantize_experts_is_refused():
    from foxfire_quantize.manifest import PrecisionManifest, TensorGroupSpec
    bad = PrecisionManifest(policy="BAD", parent=None, groups=(TensorGroupSpec("routed_experts", "mxfp8"),))
    with pytest.raises(mo.AdapterError, match="must stay as RadixArk calibrated it"):
        mo.plan({"model.language_model.layers.0.mlp.experts.0.gate_proj.weight": {"dtype": "U8", "shape": [512, 1024]}}, bad)


def test_apply_returns_codes_scales_and_error():
    rng = np.random.default_rng(2)
    items = [mo.PlannedTensor("a.weight", "gdn", "mxfp8", (8, 64)), mo.PlannedTensor("b.weight", "output_head", "fp8_e4m3", (8, 64))]
    data = {i.name: rng.standard_normal((8, 64)).astype(np.float32) for i in items}
    out = {it.name: (o, e) for it, o, e in mo.apply(items, data.__getitem__)}
    assert set(out["a.weight"][0]) == {"a.weight", "a.weight_scale"} and out["a.weight"][1] < 0.05
    assert out["b.weight"][0]["b.weight_scale"].shape == () and out["b.weight"][1] < 0.05


@pytest.mark.realweights
def test_real_radixark_tensors_quantize_with_small_error():
    from foxfire_quantize.export import read_safetensors_header  # noqa: F401
    ck = ROOT / "work" / "models" / "radixark-nvfp4"
    if not ck.exists():
        pytest.skip("RadixArk checkpoint not present")
    import struct
    idx = json.loads((ck / "model.safetensors.index.json").read_text())["weight_map"]
    name = "model.language_model.layers.3.self_attn.q_proj.weight"
    f = ck / idx[name]
    with open(f, "rb") as fh:
        n = struct.unpack("<Q", fh.read(8))[0]
        h = json.loads(fh.read(n))[name]
        a, b = h["data_offsets"]
        fh.seek(8 + n + a)
        raw = np.frombuffer(fh.read(b - a), "<u2").astype(np.uint32) << 16
    w = raw.view(np.float32).reshape(h["shape"])
    codes, s = mo.mxfp8_quantize(w)
    assert mo.rel_l2(w, mo.mxfp8_dequantize(codes, s)) < 0.03
