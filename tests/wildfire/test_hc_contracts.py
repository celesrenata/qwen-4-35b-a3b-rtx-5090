"""hc_contracts: arithmetic helpers, the two read-contract models on small synthetic matrices, and (pack present) the real hc8 tensors."""
import json
import os
import pathlib
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import hc_contracts as hc  # noqa: E402
import hc_reference as hr  # noqa: E402

PACK = pathlib.Path(os.environ.get("FOXFIRE_PACK", "")) if os.environ.get("FOXFIRE_PACK") else None
for cand in (ROOT / "work" / "packs" / "qwen4-radixark-nvfp4-text.basalt",
             ROOT.parent.parent / "work" / "packs" / "qwen4-radixark-nvfp4-text.basalt"):
    if PACK is None and cand.exists():
        PACK = cand
N, HC, LR = 64, 4, 32


def to_bf16(a):
    u = np.asarray(a, np.float32).view(np.uint32)
    return ((u + 0x7FFF + ((u >> 16) & 1)) >> 16).astype(np.uint16)


def small(seed=0, scale=0.05):
    rng = np.random.default_rng(seed)
    Wd = to_bf16(rng.standard_normal((LR, HC * N)) * scale)
    Wu = to_bf16(rng.standard_normal((HC * N, LR)) * scale)
    Wi = to_bf16(rng.standard_normal((HC, HC * N)) * scale)
    wn = (1 + 0.1 * rng.standard_normal(HC * N)).astype(np.float32)
    R = rng.standard_normal((3, HC, N))
    return R, wn, Wd, Wu, Wi


def test_fma32_rounds_once():
    a, b, c = np.float32(1 + 2 ** -12), np.float32(1 + 2 ** -12), np.float32(-1)
    assert hc.fma32(a, b, c) == np.float32(2 ** -11 + 2 ** -24)          # a*b = 1 + 2^-11 + 2^-24 exactly; unfused would lose 2^-24
    assert np.float32(a * b) + c == np.float32(2 ** -11)


def test_hi_lo_split_error_is_relative_2_pow_minus_21_plus_the_f16_subnormal_quantum():
    # f16 subnormals stop at 2^-24: a lo part below 6.1e-5 (|x| below about 0.1) is quantised, so the error has an absolute floor of 2^-25
    x = np.random.default_rng(1).standard_normal(100000).astype(np.float32) * 3
    hi, lo = hc.split_hi_lo(x)
    err = np.abs((hi.astype(np.float64) + lo) - x)
    assert (err <= 2.0 ** -21 * np.abs(x) + 2.0 ** -25 * 1.01).all()
    assert np.abs(hi - x).max() > 1e-5                                # hi alone is a plain f16 rounding
    big = np.abs(x) > 1.0
    assert (err[big] / np.abs(x[big])).max() < 2.0 ** -21


def test_expf_fast_is_close_to_exp_but_not_identical():
    x = np.linspace(-20, 20, 4001, dtype=np.float32)
    fast, acc = hc.expf_fast(x), hc.expf_acc(x)
    rel = np.abs(fast.astype(np.float64) - acc) / acc
    assert rel.max() < 5e-6 and rel.max() > 0


def test_contract_models_track_the_float64_oracle_on_the_same_int8_weights():
    R, wn, Wd, Wu, Wi = small()
    out = hc.compare_reads(R, wn, Wd, Wu, Wi)
    for name in ("lo", "mixed", "inject"):
        o = out[name]
        assert o["control_vs_oracle_int8"]["rel_l2"] < 5e-6, name
        assert o["upstream_vs_oracle_int8"]["rel_l2"] < 5e-6, name
        assert o["control_vs_upstream"]["rel_l2"] < 5e-6, name
        assert o["int8_weights_vs_bf16_weights_float64"]["rel_l2"] > 1e-4, name   # the 8-bit weights, shared by both contracts


def test_models_are_not_bitwise_equal_to_each_other():
    R, wn, Wd, Wu, Wi = small(seed=3)
    qd, sd = hc.prep_weights(Wd)
    qu, su = hc.prep_weights(Wu)
    qi, si = hc.prep_weights(Wi)
    a = hc.read_contract("control", hc.fl32(R), wn, qd, sd, qu, su, qi, si)
    b = hc.read_contract("upstream", hc.fl32(R), wn, qd, sd, qu, su, qi, si)
    assert not np.array_equal(a["mixed"], b["mixed"]) or not np.array_equal(a["lo"], b["lo"])


def test_apply_path_with_previous_write():
    R, wn, Wd, Wu, Wi = small(seed=5)
    rng = np.random.default_rng(9)
    out = hc.compare_reads(R, wn, Wd, Wu, Wi, bo=rng.standard_normal((3, N)), inj=rng.standard_normal((3, HC)))
    assert out["mixed"]["control_vs_oracle_int8"]["rel_l2"] < 5e-6 and out["mixed"]["upstream_vs_oracle_int8"]["rel_l2"] < 5e-6


def test_ulp_stats_zero_for_equal_and_one_ulp_detected():
    x = np.array([1.0, 2.0, 3.0], np.float32)
    assert hc.ulp_stats(x, x)["max_ulp"] == 0
    y = x.copy()
    y[1] = np.nextafter(y[1], np.float32(3))
    assert hc.ulp_stats(x, y)["max_ulp"] == pytest.approx(1.0)


def test_committed_result_schema():
    d = json.loads((ROOT / "results" / "wildfire" / "overdrive2" / "hc-contracts.json").read_text())
    assert d["evidence_class"] == "source-derived" and "synthetic" in d["label"]
    assert [(c["layer"], c["half"]) for c in d["cells"]][-1] == (None, "output")
    for c in d["cells"]:
        for name, r in c["reads"].items():
            assert r["control_vs_upstream"]["rel_l2"] < 1e-5, (c["layer"], name)
            assert r["int8_weights_vs_bf16_weights_float64"]["rel_l2"] > 1e-3


@pytest.mark.skipif(PACK is None or not PACK.exists(), reason="R0 pack not present (set FOXFIRE_PACK or use the main checkout's work/packs)")
def test_real_pack_layer_zero_matches_committed_result():
    r = hc.run_pack(str(PACK), [0], tokens=4, seed=0)
    committed = json.loads((ROOT / "results" / "wildfire" / "overdrive2" / "hc-contracts.json").read_text())
    mine = {(c["layer"], c["half"]): c for c in r["cells"]}
    for c in committed["cells"]:
        if c["layer"] == 0 and (c["layer"], c["half"]) in mine:   # later cells draw from a longer random stream
            for name in c["reads"]:
                a = c["reads"][name]["control_vs_upstream"]["rel_l2"]
                b = mine[(c["layer"], c["half"])]["reads"][name]["control_vs_upstream"]["rel_l2"]
                assert a == pytest.approx(b, rel=0.05), name   # float64 BLAS order can flip an fp32 rounding in a few elements
